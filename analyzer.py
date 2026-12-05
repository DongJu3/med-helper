"""Calls the AI gateway and validates the medicine JSON.

Never logs the API key, the request body, or the raw model response.
"""
import base64
import json
import logging
import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
PROMPT_PATH = BASE_DIR / "prompts" / "system_prompt.txt"
TRANSCRIBE_PROMPT_PATH = BASE_DIR / "prompts" / "transcribe_prompt.txt"
TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 2  # first try + one retry on parse/validation failure
CHECK_NEEDED = "확인 필요"
UNREADABLE_MARK = "[읽을 수 없음]"
NO_TEXT = "NO_TEXT"

MEDICINE_STR_FIELDS = ["name", "dose", "days", "how_to", "source_text", "note"]

log = logging.getLogger(__name__)


class AnalyzeError(Exception):
    """Error whose message is safe to show to the user (Korean)."""


class InvalidResponse(Exception):
    """Model output could not be parsed or failed schema validation."""


def _config():
    base_url = os.getenv("FACTCHAT_BASE_URL", "").strip().rstrip("/")
    api_key = os.getenv("FACTCHAT_API_KEY", "").strip()
    model = os.getenv("MODEL", "").strip()
    if not (base_url and api_key and model):
        raise AnalyzeError("서버 설정이 완료되지 않았습니다. 관리자에게 알려 주세요.")
    return base_url, api_key, model


def _call_model(content, prompt_path):
    """Send one user message (str or content blocks); return content[0].text."""
    base_url, api_key, model = _config()
    system_prompt = prompt_path.read_text(encoding="utf-8")
    try:
        res = requests.post(
            f"{base_url}/v1/messages",
            headers={
                "authorization": f"Bearer {api_key}",
                "content-type": "application/json",
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": model,
                "max_tokens": 2048,
                "system": system_prompt,
                "messages": [{"role": "user", "content": content}],
            },
            timeout=TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        log.warning("AI call timed out")
        raise AnalyzeError("응답이 너무 오래 걸립니다. 잠시 후 다시 시도해 주세요.")
    except requests.RequestException as exc:
        log.warning("AI call failed: %s", type(exc).__name__)
        raise AnalyzeError("AI 서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.")

    if res.status_code != 200:
        log.warning("AI call returned HTTP %s", res.status_code)
        raise AnalyzeError("AI 서버에서 오류가 났습니다. 잠시 후 다시 시도해 주세요.")

    try:
        return res.json()["content"][0]["text"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise InvalidResponse("unexpected gateway response shape")


def _strip_code_fence(raw):
    raw = raw.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.DOTALL)
    return match.group(1) if match else raw


def _normalize(s):
    return re.sub(r"\s+", "", s)


# Korean number words before a counter ("한 알", "하루 두 번") -> digits.
_KOREAN_NUM = {"한": "1", "하나": "1", "두": "2", "둘": "2", "세": "3", "셋": "3", "네": "4", "넷": "4",
               "다섯": "5", "여섯": "6", "일곱": "7", "여덟": "8", "아홉": "9", "열": "10"}
_KOREAN_NUM_RE = re.compile(r"(하나|다섯|여섯|일곱|여덟|아홉|한|두|둘|세|셋|네|넷|열)\s*(?=알|정|캡슐|포|번|회|스푼|봉|방울)")
_COUNT_RE = re.compile(r"(\d+)\s*(?:회|번)")


def _with_digits(s):
    return _KOREAN_NUM_RE.sub(lambda m: _KOREAN_NUM[m.group(1)], s)


def _mark_uncertain(item, reason, kind, changed=False):
    """Flag an item as uncertain with a short reason.

    Logs only the kind (no content), and only when the safety net actually changed
    the AI result (a field was cleared, or the item was not yet uncertain).
    """
    if changed or not item["uncertain"]:
        log.info("safety_net: %s", kind)
    item["uncertain"] = True
    if reason not in item["note"]:
        item["note"] = f"{item['note']} / {reason}" if item["note"] else reason


def _check_against_source(item):
    """Server-side safety net: dose and daily count must come from the source sentence."""
    source = item["source_text"]
    src_norm = _normalize(source).lower()
    src_digits = _normalize(_with_digits(source)).lower()

    # Dose: the exact dose text (e.g. "1정", "10mL") must appear in the source.
    dose = _normalize(item["dose"]).lower()
    if dose and dose not in src_norm and dose not in src_digits:
        item["dose"] = ""
        _mark_uncertain(item, "한 번에 먹는 양이 원문에 없음", "dose_not_in_source", changed=True)

    # Daily count: must be written as a number (1일 N회, 하루 N번).
    count = _COUNT_RE.search(_with_digits(source))
    if count is None:
        # Keep only times whose words are all in the source; drop invented ones.
        grounded = [t for t in item["times"]
                    if all(tok in source for tok in re.split(r"[\s·,/]+", t) if tok)]
        if len(grounded) != len(item["times"]):
            log.info("safety_net: %s", "times_not_in_source")
        item["times"] = grounded
        _mark_uncertain(item, "하루 몇 번 먹는지 적혀 있지 않음", "count_missing")
    elif item["times"] and len(item["times"]) != int(count.group(1)):
        _mark_uncertain(item, "먹는 때 개수가 원문의 하루 횟수와 다름", "count_mismatch")


def _validate(data, input_text):
    if not isinstance(data, dict):
        raise InvalidResponse("root is not an object")
    if not isinstance(data.get("medicines"), list):
        raise InvalidResponse("medicines is not a list")
    if not isinstance(data.get("unreadable"), bool):
        raise InvalidResponse("unreadable is not a bool")
    if not isinstance(data.get("message"), str):
        raise InvalidResponse("message is not a string")

    clean = []
    for m in data["medicines"]:
        if not isinstance(m, dict):
            raise InvalidResponse("medicine is not an object")
        for field in MEDICINE_STR_FIELDS:
            if not isinstance(m.get(field), str):
                raise InvalidResponse(f"medicine.{field} is not a string")
        if not isinstance(m.get("times"), list) or not all(isinstance(t, str) for t in m["times"]):
            raise InvalidResponse("medicine.times is not a list of strings")
        if not isinstance(m.get("uncertain"), bool):
            raise InvalidResponse("medicine.uncertain is not a bool")

        item = {k: m[k] for k in MEDICINE_STR_FIELDS + ["times", "uncertain"]}
        # Rule: no item without a source sentence from the input.
        if not item["source_text"].strip():
            continue
        # Safety net: if the quoted source is not in the input, flag it.
        if _normalize(item["source_text"]) not in _normalize(input_text):
            _mark_uncertain(item, "원문과 일치하지 않음", "source_mismatch")
        _check_against_source(item)
        # Missing key info or an unreadable mark is treated as uncertain.
        if not (item["dose"] and item["times"] and item["days"]):
            item["uncertain"] = True
        if UNREADABLE_MARK in item["source_text"]:
            item["uncertain"] = True
        if item["uncertain"] and CHECK_NEEDED not in item["note"]:
            item["note"] = f"{CHECK_NEEDED}: {item['note']}".rstrip(": ")
        clean.append(item)

    result = {"medicines": clean, "unreadable": data["unreadable"], "message": data["message"]}
    if not clean and not result["unreadable"]:
        result["unreadable"] = True
        result["message"] = result["message"] or "약 정보를 찾지 못했습니다. 약 봉지에 적힌 글자를 그대로 입력해 주세요."
    return result


def analyze_text(text):
    """Return validated result dict or raise AnalyzeError."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            raw = _call_model(text, PROMPT_PATH)
            data = json.loads(_strip_code_fence(raw))
            return _validate(data, text)
        except (json.JSONDecodeError, InvalidResponse) as exc:
            reason = "invalid JSON" if isinstance(exc, json.JSONDecodeError) else str(exc)
            log.warning("Attempt %d failed validation: %s", attempt, reason)
    raise AnalyzeError("결과를 정리하지 못했습니다. 잠시 후 다시 시도해 주세요.")


def detect_image_type(data):
    """Return media type from magic bytes, or None if unsupported."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return None


def transcribe_image(image_bytes, media_type):
    """Return the text read from the image, or "" if nothing readable.

    The image only lives in memory for this call; it is never written to disk.
    """
    content = [
        {"type": "image", "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64.b64encode(image_bytes).decode("ascii"),
        }},
        {"type": "text", "text": "이 사진에 적힌 글자를 규칙대로 옮겨 적어 줘."},
    ]
    try:
        text = _call_model(content, TRANSCRIBE_PROMPT_PATH).strip()
    except InvalidResponse:
        raise AnalyzeError("사진을 읽지 못했습니다. 잠시 후 다시 시도해 주세요.")
    # Nothing but unreadable marks counts as no text.
    if not text.replace(UNREADABLE_MARK, "").strip() or text == NO_TEXT:
        return ""
    return text


PHOTO_UNREADABLE_MESSAGE = "사진에서 약 안내 글자를 읽지 못했습니다. 글자가 잘 보이게 밝은 곳에서 다시 찍어 주세요."


def analyze_image(image_bytes, media_type):
    """Transcribe the photo, then run the same text analysis on the transcript."""
    transcript = transcribe_image(image_bytes, media_type)
    if not transcript:
        return {"medicines": [], "unreadable": True,
                "message": PHOTO_UNREADABLE_MESSAGE, "transcript": ""}
    result = analyze_text(transcript)
    if result["unreadable"]:
        result["message"] = PHOTO_UNREADABLE_MESSAGE
    result["transcript"] = transcript
    return result
