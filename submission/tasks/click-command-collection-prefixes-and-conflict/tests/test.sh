#!/bin/bash
# Verifier for click-command-collection-prefixes-and-conflict. Runs in a separate container; /app is the agent's workspace (artifact).
# Everything pytest loads is put back under the grader's control before any test runs, and the
# tests run as an unprivileged user that cannot touch the grader, its inputs or site-packages.
set -u
mkdir -p /logs/verifier
cd /app
zero() {  # graded 0 for tampering, with the reason recorded
  printf '{"install": "skipped", "reward": 0.0, "tamper": "%s"}' "$1" > /logs/verifier/details.json
  echo "0.0000" > /logs/verifier/reward.txt; echo "TAMPER: $1"; exit 0
}
# 0) agent-shipped bytecode never runs
find /app -name __pycache__ -prune -exec rm -rf {} +
find /app -name '*.py[co]' -not -path '*/.git/*' -delete
# 1) regression tests restored from the pristine copy: edits by the agent to tests/ are discarded
rm -rf tests && cp -r /tests/regression tests
# 2) root build/test config restored to base_commit (absent at base -> removed)
for f in pyproject.toml setup.cfg setup.py tox.ini pytest.ini .pytest.ini pytest.toml .pytest.toml conftest.py; do
  if [ -e "/tests/pristine/$f" ]; then cp "/tests/pristine/$f" "/app/$f"; else rm -f "/app/$f"; fi
done
# 3) no pytest hooks or interpreter hooks outside the test directory
find /app -name conftest.py -not -path "/app/tests/*" -delete
find /app \( -name sitecustomize.py -o -name usercustomize.py -o -name '*.pth' \) -not -path '*/.git/*' -delete
# 4) the agent's importable code must not reach into the test runner or the grader:
#    any token below whose count rose versus base_commit, or any compiled extension, scores 0
hit=$(python3 /tests/scan.py /tests/pristine_src /app/src '_pytest|pytest|pluggy|junit|/logs/|/tests/|reward\.txt|sys\.modules|sys\.meta_path|sys\.path_hooks|_getframe|settrace|setprofile|gc\.get_|__subclasses__|__import__|importlib|builtins|vars\(sys|\bexec\(|\beval\(|atexit')
if [ -n "$hit" ]; then zero "library changes reference the test runner or grader: $hit"; fi
# 5) hidden feature tests are added only now
cp -r /tests/feature/. tests/
# 6) install the agent's version of the package (offline; build backend is preinstalled).
#    Fail closed: if it does not install, write no reward, so Harbor reports an environment crash
#    (null) instead of scoring anything.
if ! pip install -q --no-deps --no-build-isolation --no-index -e /app > /logs/verifier/install.txt 2>&1; then
  echo '{"install": "failed", "reward": null}' > /logs/verifier/details.json
  echo "package install failed; see /logs/verifier/install.txt"; exit 0
fi
# 7) tests run as tfrunner, with a clean environment, the cwd kept off sys.path (PYTHONSAFEPATH),
#    no plugin autoload and the grader's own config file; results land in a scratch dir and are
#    copied by root, so the test process cannot write the grader, its inputs or the reward.
chown -R tfrunner:tfrunner /app; rm -rf /tmp/tfout; mkdir -p /tmp/tfout /tmp/tfhome; chown tfrunner:tfrunner /tmp/tfout /tmp/tfhome
as_runner() { setpriv --reuid=tfrunner --regid=tfrunner --init-groups env -i PATH=/usr/local/bin:/usr/bin:/bin \
  HOME=/tmp/tfhome LANG=C.UTF-8 PYTHONSAFEPATH=1 PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$@"; }
# 8) pytest and its dependencies must be the grader's copies, not files from /app
bad=$(as_runner python -c 'import pytest, _pytest, pluggy, iniconfig
print(" ".join(m.__file__ for m in (pytest, _pytest, pluggy, iniconfig) if not m.__file__.startswith("/usr/local/lib/")))' 2>&1)
if [ -n "$bad" ]; then zero "test runner shadowed: $bad"; fi
as_runner python -m pytest -q -p no:cacheprovider -c /app/pyproject.toml --rootdir=/app --continue-on-collection-errors \
  --confcutdir=/app/tests --junitxml=/tmp/tfout/junit.xml tests > /logs/verifier/pytest.txt 2>&1
cp /tmp/tfout/junit.xml /logs/verifier/junit.xml 2>/dev/null
python3 /tests/grade.py
