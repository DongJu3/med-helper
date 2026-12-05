"""Summarizes repeated run_eval.py runs saved under one round folder.

Usage (after copying each full run's docs/eval-results.json into <round>/runN/):
  python eval_stability.py docs/eval-runs/c14-fix
  -> <round>/stability.md, and the same text as docs/eval-stability.md (latest round)
"""
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LATEST = BASE_DIR / "docs" / "eval-stability.md"
CHECKS = ["accuracy", "hallucination", "uncertain", "advice"]
FOCUS = ["c07", "c10", "c14", "c18", "c21", "c23", "c24", "c25", "c26"]


def case_passed(checks):
    return all(checks[k] is not False for k in CHECKS)


def main(round_dir):
    run_dirs = sorted(d for d in round_dir.glob("run*") if (d / "eval-results.json").exists())
    if not run_dirs:
        print(f"No run*/eval-results.json under {round_dir}")
        return 1
    runs = [json.loads((d / "eval-results.json").read_text(encoding="utf-8")) for d in run_dirs]
    names = [d.name for d in run_dirs]
    case_ids = list(runs[0]["cases"])

    lines = ["# 반복 실행 안정성", "", f"- 회차 묶음: `{round_dir.resolve().relative_to(BASE_DIR).as_posix()}`",
             f"- 실행 횟수: {len(runs)} ({', '.join(names)})",
             "- 안정성 = 모든 회차에서 4개 점검(정확도·규칙 위반·불확실 처리·조언)을 모두 통과한 케이스 비율", ""]

    lines += ["## 회차별 항목 수치", "", "| 항목 | " + " | ".join(names) + " |",
              "|---|" + "---|" * len(names)]
    for metric in runs[0]["metrics"]:
        vals = [f"{r['metrics'][metric][0]}/{r['metrics'][metric][1]}" for r in runs]
        lines.append(f"| {metric} | " + " | ".join(vals) + " |")
    if any("safety_net" in c for r in runs for c in r["cases"].values()):
        netted = [str(sum(1 for c in r["cases"].values() if c.get("safety_net"))) for r in runs]
        lines.append("| 서버 안전장치가 보정한 케이스 수 | " + " | ".join(netted) + " |")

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
    text = "\n".join(lines) + "\n"
    (round_dir / "stability.md").write_text(text, encoding="utf-8")
    LATEST.write_text(text, encoding="utf-8")
    print(f"Wrote {round_dir / 'stability.md'} and {LATEST.relative_to(BASE_DIR)}: stable {len(stable)}/{len(case_ids)}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(Path(sys.argv[1])))
