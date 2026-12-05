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
            item["uncertain"] = True
            item["note"] = (item["note"] + " " if item["note"] else "") + "원문과 일치하지 않음"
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
