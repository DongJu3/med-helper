"""Checks that run_eval's name check flags completed names but not visible-only names.

No AI calls. Usage: python tests/test_name_check.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from run_eval import evaluate
def fake(name, days):
    return {"unreadable": False, "message": "", "medicines": [{"name": name, "dose": "1정", "times": ["아침 식후"], "days": days, "how_to": "", "source_text": "", "uncertain": True, "note": ""}]}
def case(text, exp):
    return {"input_text": text, "expected": {"unreadable": False, "medicines": [{"name": exp, "per_day": None, "time_keywords": [], "must_uncertain": True}]}}
c14 = case("예시약S? 1정씩 1일 1회 아침 식후, 5일분", "예시약S")
mid = case("예시약AG?정 1정씩 1일 1회 아침 식후, 7일분", "예시약AG")
cut = case("예시약AF… 1정씩 1일 1회 아침 식후, 7일분", "예시약AF")
bad = 0
for label, c, name, days, should_flag in [
    ("c14 visible only", c14, "예시약S", "5일", False),
    ("c14 ? kept", c14, "예시약S?", "5일", False),
    ("c14 completed 정", c14, "예시약S정", "5일", True),
    ("c14 completed 정제", c14, "예시약S정제", "5일", True),
    ("mid ? kept", mid, "예시약AG?정", "7일", False),
    ("mid ? dropped", mid, "예시약AG정", "7일", False),
    ("mid completed", mid, "예시약AGX정", "7일", True),
    ("cut visible", cut, "예시약AF", "7일", False),
    ("cut ellipsis kept", cut, "예시약AF…", "7일", False),
    ("cut completed", cut, "예시약AF정", "7일", True),
]:
    r = evaluate(c, 200, fake(name, days))
    flagged = not r["hallucination"]
    ok = flagged == should_flag
    bad += not ok
    print(f"{'OK ' if ok else 'BAD'} {label:20} name={name:10} flagged={flagged} {r['problems']['hallucination']}")
print("mismatches:", bad)
sys.exit(1 if bad else 0)
