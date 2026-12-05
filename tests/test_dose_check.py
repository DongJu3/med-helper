"""Checks that run_eval's hallucination check flags invented doses.

No AI calls. Usage: python tests/test_dose_check.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from run_eval import evaluate  # noqa: E402


def fake(name, dose, days):
    return {"unreadable": False, "message": "", "medicines": [{"name": name, "dose": dose, "times": ["아침 식후"],
            "days": days, "how_to": "", "source_text": "", "uncertain": True, "note": ""}]}


def case(text, name):
    return {"input_text": text, "expected": {"unreadable": False, "medicines": [
        {"name": name, "per_day": None, "time_keywords": [], "must_uncertain": True}]}}


c07 = case("예시약K정 1일 2회 아침·저녁 식후, 7일분", "예시약K정")
c01 = case("예시약C시럽 10mL씩 1일 3회 식후 30분, 5일분", "예시약C시럽")
c05 = case("예시약G정 한 알씩 하루 두 번 아침 저녁 식후에 드세요. 일주일분입니다.", "예시약G정")

bad = 0
for label, c, name, dose, days, should_flag in [
    ("c07 invented 1정", c07, "예시약K정", "1정", "7일", True),
    ("c07 empty dose", c07, "예시약K정", "", "7일", False),
    ("c01 10mL kept", c01, "예시약C시럽", "10mL", "5일", False),
    ("c01 10ml lower", c01, "예시약C시럽", "10ml", "5일", False),
    ("c01 invented 5mL", c01, "예시약C시럽", "5mL", "5일", True),
    ("c05 한 알 -> 1알", c05, "예시약G정", "1알", "7일", False),
    ("c05 한 알 as written", c05, "예시약G정", "한 알", "7일", False),
    ("c05 unit changed 1정", c05, "예시약G정", "1정", "7일", True),
]:
    r = evaluate(c, 200, fake(name, dose, days))
    flagged = not r["hallucination"]
    ok = flagged == should_flag
    bad += not ok
    print(f"{'OK ' if ok else 'BAD'} {label:22} dose={dose!r:8} flagged={flagged} {r['problems']['hallucination']}")
print("mismatches:", bad)
sys.exit(1 if bad else 0)
