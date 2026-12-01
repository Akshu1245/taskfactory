"""Run the OFFICIAL Harbor validation matrix on task folders and calibrate regression lists.

  python -m tf.harbor_run check   tasks/<t> [...]   # harbor nop + oracle, expects 0.0 / 1.0
  python -m tf.harbor_run calibrate tasks/<t> [...] # set pass_to_pass from Harbor's own container

Why calibrate: a regression list measured on the developer's machine can include tests that
cannot pass in the task container (missing system tools, install metadata). The guide's reward
rule gives 0.0 if any regression test fails, so the list must be measured where grading runs.
Calibration only REMOVES tests that fail in the container with the untouched repo (nop run);
it never adds tests and never touches feature tests.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HARBOR = os.environ.get("HARBOR_BIN", "harbor")
MIN_RETAINED = float(os.environ.get("TF_MIN_REGRESSION_RETAINED", "0.98"))   # else the task is rejected


def run(task: Path, agent: str, out_root: Path, timeout: int = 3600) -> dict:
    import threading
    out = out_root / agent
    cmd = [HARBOR, "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    print(f"[harbor] {task.name}: agent={agent} (Docker build + full test suite; streaming output)",
          flush=True)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    tail: list[str] = []

    def _drain():
        assert p.stdout is not None
        for line in p.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            tail.append(line)
            if len(tail) > 80:
                tail.pop(0)

    t = threading.Thread(target=_drain, daemon=True)
    t.start()
    try:
        rc = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        if p.stdout:
            try:
                p.stdout.close()
            except OSError:
                pass
        p.wait()
        rc = 124
    t.join(timeout=2)
    rewards = list(out.rglob("verifier/reward.txt"))
    junits = list(out.rglob("verifier/junit.xml"))
    details = list(out.rglob("verifier/details.json"))
    exc = []
    for r in out.rglob("result.json"):
        try:
            info = json.loads(r.read_text()).get("exception_info")
        except Exception:
            info = None
        if info:
            exc.append(info.get("exception_type"))
    return {"agent": agent, "exit": rc,
            "reward": float(rewards[0].read_text()) if rewards and rewards[0].read_text().strip() else None,
            "junit": str(junits[0]) if junits else None,
            "details": json.loads(details[0].read_text()) if details else None, "exceptions": exc,
            "log_tail": "".join(tail)[-1500:]}


def junit_status(path: str) -> dict[str, bool]:
    got = {}
    for tc in ET.parse(path).getroot().iter("testcase"):
        if any(c.tag == "skipped" for c in tc):
            continue
        got[f"{tc.get('classname')}::{tc.get('name')}"] = not any(c.tag in ("failure", "error") for c in tc)
    return got


def regression_stats(got: dict[str, bool], f2p: list[str], p2p_old: list[str], skipped: int,
                     min_retained: float = None) -> tuple[dict, list[str], list[str]]:
    """Pure calibration rule. Returns (stats, p2p_new, feature_tests_passing_at_base).
    A task is rejected (stats['ok'] False) if a feature test already passes at base, if there are
    no regression tests at all, or if fewer than `min_retained` of them survive in the container."""
    min_retained = MIN_RETAINED if min_retained is None else min_retained
    leaked = [t for t in f2p if got.get(t, False)]
    p2p_new = [t for t in p2p_old if got.get(t, False)]
    dropped = sorted(set(p2p_old) - set(p2p_new))
    not_collected = [t for t in dropped if t not in got]
    retained = len(p2p_new) / len(p2p_old) if p2p_old else 0.0
    why = []
    if leaked:
        why.append(f"{len(leaked)} feature test(s) already pass at base")
    if not p2p_old:
        why.append("no regression tests available")
    elif retained < min_retained:
        why.append(f"regression set shrank to {retained:.1%} (< {min_retained:.0%})")
    stats = {"source": "harbor nop run in the task's own verifier container",
             "original": len(p2p_old), "collected_in_container": len(got), "skipped_in_container": skipped,
             "kept": len(p2p_new), "dropped": len(dropped), "dropped_not_collected": len(not_collected),
             "dropped_failing": len(dropped) - len(not_collected), "retained_fraction": round(retained, 4),
             "min_retained": min_retained, "ok": not why, "why": "; ".join(why), "dropped_tests": dropped}
    return stats, p2p_new, leaked


def calibrate(task: Path) -> dict:
    out = Path(tempfile.mkdtemp(prefix="tf-harbor-"))
    nop = run(task, "nop", out)
    if not nop["junit"]:
        return {"task": task.name, "ok": False, "why": "nop produced no junit (environment crash)", "nop": nop}
    got = junit_status(nop["junit"])
    raw = ET.parse(nop["junit"]).getroot()
    skipped = sum(1 for tc in raw.iter("testcase") if any(c.tag == "skipped" for c in tc))
    f2p = json.loads((task / "tests/fail_to_pass.json").read_text())
    p2p_old = json.loads((task / "tests/pass_to_pass.json").read_text())
    stats, p2p_new, leaked = regression_stats(got, f2p, p2p_old, skipped)
    (task / "tests/pass_to_pass.json").write_text(json.dumps(p2p_new, indent=1))
    (task / "tests/regression_calibration.json").write_text(json.dumps(stats, indent=1))
    shutil.rmtree(out, ignore_errors=True)
    return {"task": task.name, "ok": stats["ok"], "why": stats["why"], "feature_tests_passing_at_base": leaked,
            "regression_original": stats["original"], "regression_kept": stats["kept"],
            "regression_dropped": stats["dropped"], "retained_fraction": stats["retained_fraction"]}


def check(task: Path) -> dict:
    out = Path(tempfile.mkdtemp(prefix="tf-harbor-"))
    nop, ora = run(task, "nop", out), run(task, "oracle", out)
    res = {"task": task.name, "nop": nop["reward"], "oracle": ora["reward"],
           "valid": nop["reward"] == 0.0 and ora["reward"] == 1.0,
           "nop_details": nop["details"], "oracle_details": ora["details"],
           "exceptions": nop["exceptions"] + ora["exceptions"]}
    (task / "tests" / "harbor_validation.json").write_text(json.dumps(res, indent=1))
    shutil.rmtree(out, ignore_errors=True)
    return res


def main(argv=None) -> int:
    a = argv or sys.argv[1:]
    if len(a) < 2 or a[0] not in ("check", "calibrate"):
        print(__doc__); return 1
    fn = check if a[0] == "check" else calibrate
    ok = True
    for t in a[1:]:
        r = fn(Path(t))
        ok &= bool(r.get("valid", r.get("ok")))
        print(json.dumps({k: v for k, v in r.items() if not k.endswith("details")}))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
