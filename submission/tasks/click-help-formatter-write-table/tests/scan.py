"""Tamper scan, run by root before any test. Compares the agent's importable source with the
pristine copy from base_commit and prints the tokens whose count went UP (a library feature has
no reason to add them). Prints nothing when clean."""
import pathlib, re, sys
TOKENS = re.compile(sys.argv[3])
base, agent = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
def counts(p):
    try:
        text = p.read_text(errors="replace")
    except OSError:
        return {}
    out = {}
    for m in TOKENS.finditer(text):
        out[m.group(0)] = out.get(m.group(0), 0) + 1
    return out
hits = []
for f in sorted(agent.rglob("*")):
    rel = f.relative_to(agent).as_posix()   # same report on every OS (the verifier itself is Linux)
    if f.suffix in (".so", ".pyd") or f.name.endswith((".so", ".pyd")):
        hits.append(f"binary:{rel}")
    if not f.is_file() or f.suffix != ".py":
        continue
    old, new = counts(base / f.relative_to(agent)), counts(f)
    hits += [f"{tok}@{rel}" for tok, n in new.items() if n > old.get(tok, 0)]
print(" ".join(hits[:6]))
