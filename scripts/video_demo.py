"""Recording helper: python3 scripts/video_demo.py [beat]  (works on Windows and Linux).
Runs only fast, read-only commands over the finished run in .run2/out. Press Enter between beats.
Beats: candidates, task, harbor, receipts, gate. No model calls, nothing is changed."""
import csv, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".run2" / "out"


def pause(title):
    input(f"\n=== {title} (Enter to run) ")


def candidates():
    pause("candidates.csv: what was accepted and rejected")
    rows = list(csv.DictReader((OUT / "candidates.csv").open()))
    for r in rows:
        print(f"{r['status']:9} {r['id']}  (implementer {r['implementer']}, reviewer {r['reviewer']})")
    acc = sum(r["status"] == "accepted" for r in rows)
    print(f"\n{len(rows)} candidates, {acc} accepted, {len(rows) - acc} rejected")


def task():
    pause("one task folder")
    t = OUT / "tasks" / "click-regex-param-type"
    print(sorted(p.name for p in t.iterdir()))
    print("\n--- instruction.md (first 25 lines) ---")
    print("\n".join((t / "instruction.md").read_text().splitlines()[:25]))
    print("\n--- task.toml (metadata) ---")
    print((t / "task.toml").read_text()[:900])


def harbor():
    pause("Harbor certification, saved result for each of the five tasks")
    for t in sorted((OUT / "tasks").iterdir()):
        v = json.loads((t / "tests" / "harbor_validation.json").read_text())
        print(f"{v['task']}: nop {v['nop']}  oracle {v['oracle']}  valid {v['valid']}  "
              f"feature {v['oracle_details']['feature_passed']}/{v['oracle_details']['feature_total']}  "
              f"regression {v['oracle_details']['regression_total']}")


def run(cmd):
    print("$", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT)


def receipts():
    pause("signed, hash-chained receipts")
    run([sys.executable, "-m", "tf.cli", "receipts", "--file", str(OUT / "receipts.jsonl")])


def gate():
    pause("submission gate")
    run([sys.executable, "-m", "tf.submission_check", "--tasks", str(OUT / "tasks")])


BEATS = {"candidates": candidates, "task": task, "harbor": harbor, "receipts": receipts, "gate": gate}

if __name__ == "__main__":
    for name in (sys.argv[1:] or BEATS):
        BEATS[name]()
