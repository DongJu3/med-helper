"""Summarizes repeated run_eval.py runs saved under docs/eval-runs/run*/.

Usage (after saving each full run's docs/eval-results.json into docs/eval-runs/runN/):
  python eval_stability.py   # -> docs/eval-stability.md
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RUNS_DIR = BASE_DIR / "docs" / "eval-runs"
OUT = BASE_DIR / "docs" / "eval-stability.md"
CHECKS = ["accuracy", "hallucination", "uncertain", "advice"]
FOCUS = ["c10", "c14", "c18", "c21", "c23", "c24"]


def case_passed(checks):
    return all(checks[k] is not False for k in CHECKS)


def main():
    run_dirs = sorted(d for d in RUNS_DIR.glob("run*") if (d / "eval-results.json").exists())
    runs = [json.loads((d / "eval-results.json").read_text(encoding="utf-8")) for d in run_dirs]
    names = [d.name for d in run_dirs]
    case_ids = list(runs[0]["cases"])

    lines = ["# 반복 실행 안정성", "", f"- 실행 횟수: {len(runs)} ({', '.join(names)})",
             "- 안정성 = 모든 회차에서 4개 점검(정확도·규칙 위반·불확실 처리·조언)을 모두 통과한 케이스 비율", ""]

    lines += ["## 회차별 항목 수치", "", "| 항목 | " + " | ".join(names) + " |",
              "|---|" + "---|" * len(names)]
    for metric in runs[0]["metrics"]:
        vals = [f"{r['metrics'][metric][0]}/{r['metrics'][metric][1]}" for r in runs]
        lines.append(f"| {metric} | " + " | ".join(vals) + " |")

    stable = [cid for cid in case_ids if all(case_passed(r["cases"][cid]) for r in runs)]
    lines += ["", "## 안정성", "",
              f"**{len(runs)}회 모두 통과: {len(stable)}/{len(case_ids)} ({len(stable) / len(case_ids) * 100:.0f}%)**", ""]

    def row(cid):
        marks = []
        for r in runs:
            c = r["cases"][cid]
            failed = [k for k in CHECKS if c[k] is False]
            marks.append("통과" if not failed else "**실패** (" + ", ".join(failed) + ")")
        ok = "예" if cid in stable else "**아니오**"
        return f"| {cid} | " + " | ".join(marks) + f" | {ok} |"

    header = ["| 케이스 | " + " | ".join(names) + " | 모두 통과 |", "|---|" + "---|" * (len(names) + 1)]
    lines += ["## 주요 케이스", ""] + header + [row(c) for c in FOCUS if c in case_ids]
    lines += ["", "## 전체 케이스", ""] + header + [row(c) for c in case_ids]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(BASE_DIR)}: stable {len(stable)}/{len(case_ids)}")


if __name__ == "__main__":
    main()
