import json, sys, xml.etree.ElementTree as ET
f2p = json.load(open("/tests/fail_to_pass.json")); p2p = json.load(open("/tests/pass_to_pass.json"))
got = {}
try:
    for tc in ET.parse("/logs/verifier/junit.xml").getroot().iter("testcase"):
        if any(c.tag == "skipped" for c in tc):
            continue
        got[f"{tc.get('classname')}::{tc.get('name')}"] = not any(c.tag in ("failure", "error") for c in tc)
except Exception as e:  # no report = environment crash; leave reward empty so Harbor reports null
    print("no junit report:", e); sys.exit(0)
reg_fail = [t for t in p2p if not got.get(t, False)]
passed = sum(got.get(t, False) for t in f2p)
reward = 0.0 if reg_fail or not f2p else passed / len(f2p)
open("/logs/verifier/reward.txt", "w").write(f"{reward:.4f}")
json.dump({"install": "ok", "reward": reward, "feature_passed": passed, "feature_total": len(f2p),
           "regression_failed": reg_fail[:50], "regression_total": len(p2p)},
          open("/logs/verifier/details.json", "w"), indent=1)
print(f"reward={reward:.4f} feature {passed}/{len(f2p)} regression_failures={len(reg_fail)}")
