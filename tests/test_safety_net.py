"""Checks the server-side safety net in analyzer._validate with fake model outputs.

No AI calls. Usage: python tests/test_safety_net.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analyzer import _validate  # noqa: E402


def run(source, dose, times, days="7일", uncertain=False, note=""):
    data = {"medicines": [{"name": "예시약", "dose": dose, "times": times, "days": days, "how_to": "",
                           "source_text": source, "uncertain": uncertain, "note": note}],
            "unreadable": False, "message": ""}
    return _validate(data, source)["medicines"][0]


CASES = [
    # (label, source, dose, times, expect: dict of field -> value)
    ("c07: invented dose is cleared", "예시약K정 1일 2회 아침·저녁 식후, 7일분", "1정", ["아침 식후", "저녁 식후"],
     {"dose": "", "uncertain": True}),
    ("dose written in source is kept", "예시약D정 1정씩 1일 2회 아침·저녁 식후, 7일분", "1정", ["아침 식후", "저녁 식후"],
     {"dose": "1정", "uncertain": False}),
    ("mL dose, case-insensitive", "예시약C시럽 10mL씩 1일 3회 식후 30분, 5일분", "10ml", ["아침 식후", "점심 식후", "저녁 식후"],
     {"dose": "10ml", "uncertain": False}),
    ("Korean numerals: 한 알 / 하루 두 번", "예시약G정 한 알씩 하루 두 번 아침 저녁 식후에 드세요. 일주일분입니다.", "1알", ["아침 식후", "저녁 식후"],
     {"dose": "1알", "uncertain": False}),
    ("c21: no daily count -> uncertain, time kept", "예시약AA정 1정씩 취침 전 복용, 10일분", "1정", ["취침 전"],
     {"times": ["취침 전"], "uncertain": True}),
    ("c10: no count, invented meals dropped", "예시약N정 1정씩 식후 복용, 3일분", "1정", ["아침 식후", "점심 식후", "저녁 식후"],
     {"times": [], "uncertain": True}),
    ("count 3 with meals expanded is allowed", "예시약A정 1정씩 1일 3회 식후 30분, 5일분", "1정", ["아침 식후 30분", "점심 식후 30분", "저녁 식후 30분"],
     {"uncertain": False}),
    ("count mismatch -> uncertain", "예시약D정 1정씩 1일 2회 아침·저녁 식후, 7일분", "1정", ["아침 식후"],
     {"uncertain": True}),
    ("취침 전 1회 counts as a count", "예시약B정 1정씩 취침 전 1회, 7일분", "1정", ["취침 전"],
     {"uncertain": False}),
]

bad = 0
for label, source, dose, times, expect in CASES:
    item = run(source, dose, times)
    wrong = {k: item[k] for k, v in expect.items() if item[k] != v}
    if item["uncertain"] and "확인 필요" not in item["note"]:
        wrong["note"] = item["note"]
    bad += bool(wrong)
    print(f"{'OK ' if not wrong else 'BAD'} {label:42} note={item['note']!r}" + (f" WRONG={wrong}" if wrong else ""))
print("mismatches:", bad)
sys.exit(1 if bad else 0)
