# Technical explanation

## Problem and scope
Track 1: an automated pipeline that reads one of the three starter repositories and produces 5
substantively different feature-development task packages in Harbor 0.25.x format.
Repository: pallets/click, tag 8.5.1, commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 (latest release,
full pytest suite green). Bug-fix tasks are out of scope and none are produced.

## Design decisions
1. **Models propose, tests decide.** No model ever marks a task valid. Validity = executed tests:
   new tests fail at base and pass with the reference; no regression; deterministic across two runs;
   official `harbor run` nop 0.0 and oracle 1.0 in Docker.
2. **Novelty is checked, not assumed (API-level).** Every new public name must be absent at base_commit and on
   upstream main (git grep). Ideas without a new public name are rejected (novelty unprovable).
   After implementation (and again after repair, and in replay) the reference diff itself is parsed
   with `ast`: every public function, class, method and parameter it adds must be absent at base and
   on upstream main. A diff adding no public API (internal change, local variables, copy of existing
   code) is rejected.
3. **Separation of roles.** The implementation and the tests come from different model sessions, and
   from different vendors when two are signed in. Test authors see the spec only, never the code,
   so tests check the specification, not one implementation's quirks.
4. **Contradictions are removed, never patched.** One repair round lets the implementer fix source
   (never tests). Disclosure: during repair the implementer sees the failing tests, so a repaired
   reference may be fitted to them; each task records `repaired`, and selection prefers unrepaired
   tasks. Tests that still disagree are deleted from the task and counted in the evidence.
5. **Test strength is measured, two ways.** (G6) Automatic single-defect mutants of the reference must
   be caught: flipped comparison/boolean/arithmetic operators, off-by-one integers and altered string
   literals (error messages, flags, keys); docstrings and f-string contents are never mutated.
   (G7) An adversary agent, from another vendor when available, writes plausible-but-wrong
   implementations from the instruction only; the hidden tests must reject them. If no adversary
   ran, G7 is reported "not run", never as a pass. Agent patches touching tests score 0.
6. **Variation by construction.** Ideation rotates through 8 behaviour categories (parameter types,
   option rules, help output, command structure, completion, env/config, terminal UI, testing
   utilities); selection takes one task per category first, then the most dissimilar.
7. **Grading integrity, attacked and re-tested.** A pre-release self-audit found that a 10-line root
   `conftest.py` scored 1.0 with no implementation under official Harbor. An independent Windows test
   pass then found that an agent-written `/app/pytest.py` replaced pytest itself, because
   `python -m pytest` ran with /app on sys.path. That cheat scored **1.0 under official Harbor
   against v0.11.0** (`evidence/cheat_matrix_old_verifier_v0.11.0.json`). The verifier now:
   - restores every pytest/build config name (`pyproject.toml`, `setup.cfg`, `setup.py`, `tox.ini`,
     `[.]pytest.ini`, `[.]pytest.toml`, root `conftest.py`) and passes base_commit's config with `-c`;
   - deletes conftest.py outside tests/, sitecustomize/usercustomize, `.pth` files and agent bytecode;
   - runs pytest as an unprivileged user (`tfrunner`) with a clean environment, `PYTHONSAFEPATH=1`
     (the cwd is never on sys.path), plugin autoload off and `--confcutdir`. The test process cannot
     write the grader, its inputs, site-packages or the reward;
   - grades 0 if pytest, _pytest, pluggy or iniconfig would load from anywhere but site-packages;
   - grades 0 if the agent's importable code (all of `src/`, compared with base_commit) adds runner
     or grader tokens such as `pytest`, `junit`, `/tests/`, `sys.modules`, `importlib`,
     `__subclasses__`, `atexit` or `exec(`, or adds a compiled extension. Only increases over base
     count, so click's own mentions of pytest do not trigger it.
   `python scripts/cheat_matrix.py` reproduces this with official Harbor: honest reference 1.0, do-nothing
   0.0, and 10 cheats at 0.0 (root/src conftest, sitecustomize+.pth, pytest shadowed from /app and
   /app/src, .pytest.ini and pytest.toml plugins, obfuscated in-source report patching in an existing
   and a new module, grader overwrite via atexit). Results: `evidence/cheat_matrix.json`.
   **Residual risk, stated:** code the solver writes runs inside the test process, so an attack
   obfuscated past every listed token could still patch results in memory. The token list makes that
   expensive; it does not make it impossible. The list could also reject an honest solution that
   genuinely needs one of these tokens (for example `importlib`). The oracle-1.0 check rejects any
   task whose own reference does that.
   Separate verifier container; the package is installed offline and a failed
   install fails closed (no reward, Harbor reports a crash) instead of scoring; regression tests
   restored from a pristine copy;
   the regression list is calibrated inside Harbor's own container (environment-only failures such as
   missing pager binaries are dropped and listed per task in regression_calibration.json, with
   original / collected / skipped / dropped counts). A task that keeps under 98% of its regression
   tests is rejected, so calibration cannot quietly hollow out the regression guarantee.
   G7 runs 4 adversaries and tolerates at most 1 passing (0.25). When adversaries are requested,
   fewer than 2 valid wrong patches rejects the candidate ("G7 not demonstrated"), so an adversary
   CLI outage cannot ship a task without G7; each task.toml records g7 and the run-stage check
   requires g7 = pass. Fewer than 3 valid wrong patches is labelled "low confidence" in the report.
8. **Review before spending.** A read-only reviewer from another vendor checks each spec for realism,
   novelty, compatibility, testability and ambiguity before any implementation tokens are spent; it may
   tighten rules (then novelty is re-checked) or reject.
9. **Least-code implementer.** The implementer follows reuse-first, least-code rules adapted from the
   MIT-licensed "ponytail" skill, giving small, realistic reference patches. Not applied to test
   writers: fewer tests would weaken validation.
10. **Replayable.** Every model output is stored; `featuregen replay` re-runs all gates and the export
   with no model or API key, so judges can re-verify the pipeline's decisions.
11. **Evidence integrity.** Every agent call writes an HMAC-signed, hash-chained, timestamped receipt.
   The HMAC key is TF_RECEIPT_KEY or a random per-machine key outside the repo (there is no
   built-in key); its public fingerprint is in run_info.json. This shows receipts were not altered
   after writing; it does not prove who ran them. The final bundle is sealed with Ed25519 over a
   Merkle root (tfseal). Flaky tests are recorded per candidate; any flake fails G4.
12. **Selection by mechanism, not wording.** One task per behaviour category, preferring unrepaired
   references and references that touch code no other chosen task touches; wording overlap is
   only the last tie-break.

## Environment honesty
- Task images start from `python:3.12-slim` pinned by digest (sha256:5b5fe805..., the digest Docker
  pulled on 2026-12-01), so the interpreter image is content-pinned. Building a task still needs
  network access to GitHub (clone at base_commit), Debian package mirrors and PyPI; pytest and
  flit_core are pinned, other packages are whatever the pinned image ships.
- Every git call the pipeline makes forces machine-readable output (no color, standard a/ b/
  prefixes, no commit signing), so a judge's global git config cannot change generated patches;
  the test suite passes under a deliberately hostile config. An external diff program configured
  globally (diff.external) is not overridden.
- Portability: one Python runner (`tf.run_factory`) drives every OS; the .sh and .ps1 files are
  thin launchers. No shell is used for agent commands (leading `env K=V` is parsed in Python),
  hung agents are killed by process group (POSIX) or `taskkill /T /F` (Windows), read-only git
  objects are removed explicitly, and every interpreter call uses `sys.executable`. Tested on
  Linux; Windows 11 is supported through WSL2 (WINDOWS.md). Native Windows was not run on a real
  Windows machine.

## Known test failures
`pytest tests` in the build sandbox: 62 passed, 3 failed (the same 3 fail on the unmodified base repo).
- `test_router_detects_and_separates_vendors` and `test_calibration_measures_cross_vendor_solve_rate`
  assume only the claude and codex CLIs exist. The sandbox also has agy, so the vendor sets differ
  (observed in the assertion output).
- `test_portable_env_and_readonly_rmtree`: a read-only directory was not removed on this sandbox
  filesystem. Cause not investigated.
None of the three touches the shipped tasks, the verifier or the Harbor results. There is no CI
workflow in the repository.

## Considered and rejected
- Large "AI engineering team" agent packs (frontend, backend, database, DevOps roles): this pipeline
  edits one Python library; extra roles add tokens and hand-offs without adding validation.
- Leaked commercial system prompts: not reused; their licensing is unclear and the needed patterns
  (one job per role, explicit output files, no chatter) are standard.
- Caveman-style compressed output: its own author reports a small gain over plain "be concise" and
  most agent output here is code and files; prompts instead forbid summaries and trim test output.

## Reused components
Harbor 0.25 (task format and validation runs), pytest 9.2.0, git, Docker, click's own test suite.
Ideas adapted, no code copied: ponytail (least-code rules, MIT), SWE-smith (execution-based validation), Terminal-Bench task review
(oracle/nop/static checks), FeatureBench (feature-level tasks), SWE-MERA (leakage and weak tests as
the failure modes to prevent).

<!-- RESULTS:BEGIN (generated by `python3 -m tf.report`; do not edit by hand) -->
## Models and tools used
- ideator: `agy` (vendor google, CLI 1.5.24)
- implementer: `agy` (vendor google, CLI 1.5.24)
- tester: `agy` (vendor google, CLI 1.5.24)
- reviewer: `codex` (vendor openai, CLI codex-cli 0.174.0)
- adversary: `agy` (vendor google, CLI 1.5.24)
- Agent calls (signed, hash-chained receipts): claude 2, agy 140, codex 65
- Harbor: 0.25.0; Python 3.14.10; pytest 9.2.0; Docker
- Receipt key fingerprint: `b944b1ec889ac174` (per-machine key file)
- Development of the pipeline itself: Claude (Anthropic) as a coding assistant.
- Each model's exact version is whatever the signed-in CLI used; the CLI version is recorded above.

## Results
Run started 2026-12-05T05:16:44+00:00 on https://github.com/pallets/click.git @ `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
Novelty checked against `origin/main` = `08b803cf32ceb2ae6a772c62d5da42757a897d44` (recorded at run time).

| Metric | Value |
|---|---|
| Ideas proposed | 40 |
| Candidates processed | 35 |
| Accepted by all gates | 12 |
| Rejected | 23 (no tests written 15, validity gate failed 6, no new public API 2) |
| Repair rounds used | 13 |
| Contradicting tests removed (never edited) | 27 |
| Tasks exported | 5 |
| Official Harbor nop 0.0 and oracle 1.0 | 5 / 5 |
| Mutants of the reference caught by the tests | 59 / 74 |
| Selected tasks with an unrepaired reference (cleanest evidence) | 2 / 5 |

### Variation
| Task | Category | Feature | Feature tests (fail-to-pass) | Regression tests | Mutants caught | Wrong solutions caught (G7) | Reference repaired | Harbor nop / oracle |
|---|---|---|---|---|---|---|---|---|
| click-command-collection-prefixes-and-conflict | command-structure | Source prefixes and conflict policies on CommandCollection | 7 | 2434 | 11/16 | 4/4 caught (4 attempted) | yes | 0.0 / 1.0 |
| click-envvar-file-secret-resolution | env-config | Secret-file environment variable resolution (VAR_FILE) | 21 | 2434 | 10/11 | 4/4 caught (4 attempted) | no | 0.0 / 1.0 |
| click-help-formatter-write-table | help-output | Multi-column ANSI-aware write_table on HelpFormatter | 24 | 2434 | 13/16 | 4/4 caught (4 attempted) | yes | 0.0 / 1.0 |
| click-option-multiple-bounds | option-rules | Occurrence count bounds for multiple=True options | 25 | 2434 | 12/16 | 4/4 caught (4 attempted) | yes | 0.0 / 1.0 |
| click-regex-param-type | parameter-type | Regex validation and capture ParamType | 34 | 2434 | 13/15 | 4/4 caught (4 attempted) | no | 0.0 / 1.0 |

### Size and difficulty signals (not a solve rate; calibration measures that)
| Task | Reference lines added | Files touched | Rules in spec | Feature tests | Regression tests retained |
|---|---|---|---|---|---|
| click-command-collection-prefixes-and-conflict | 97 | 1 | 4 | 7 | 2434/2434 (100.0%), 0 dropped |
| click-envvar-file-secret-resolution | 93 | 1 | 5 | 21 | 2434/2434 (100.0%), 0 dropped |
| click-help-formatter-write-table | 76 | 1 | 5 | 24 | 2434/2434 (100.0%), 0 dropped |
| click-option-multiple-bounds | 107 | 1 | 4 | 25 | 2434/2434 (100.0%), 0 dropped |
| click-regex-param-type | 125 | 3 | 5 | 34 | 2434/2434 (100.0%), 0 dropped |

### Examples of rejected candidates (rejections are evidence too)
- `mutually-exclusive-conflicts-with` (option-rules): tester did not write tests/test_feature_mutually_exclusive_conflicts_with.py
- `option-help-sections` (help-output): tester did not write tests/test_feature_option_help_sections.py
- `group-command-aliases` (command-structure): tester did not write tests/test_feature_group_command_aliases.py
- `dotenv-file-context-loading` (env-config): tester did not write tests/test_feature_dotenv_file_context_loading.py
- `prompt-confirm-max-attempts` (terminal-ui): tester did not write tests/test_feature_prompt_confirm_max_attempts.py

Novelty guarantee, stated exactly: every public function, class, method and parameter a reference
adds is absent at the base commit and on upstream main (AST comparison). This is API-level novelty;
a renamed copy of existing behaviour is caught only if it reuses an existing public name, otherwise
the spec reviewer is the defence.
<!-- RESULTS:END -->

## Authorship of the final five packages

All five packages come from one model-pipeline run (`.run2/out`, run started 2026-12-05T05:16Z).
Roles, from `run_info.json` and `candidates.csv`: ideator, implementer, tester and G7 adversary
were `agy` (CLI 1.5.24, vendor google); the spec reviewer was `codex` (codex-cli 0.174.0, vendor
openai). Each package's `task.toml` records implementer `agy` and test author `agy`, which matches
`candidates.csv`. No package was written by hand or by an outside task agent.

Plain limits of this run:

- Implementer, tester and adversary share one vendor (google). Only the spec review is from a
  different vendor. The pipeline prints a warning for this and it is accurate.
- Three of the five references were repaired after the hidden tests were shown to the implementer
  once: `click-command-collection-prefixes-and-conflict`, `click-help-formatter-write-table`,
  `click-option-multiple-bounds`. The report lists this per task ("Reference repaired"). Two
  packages, `click-envvar-file-secret-resolution` and `click-regex-param-type`, were accepted
  without repair.
- `receipts.jsonl` is shared by every run that wrote to this output folder, so its per-provider
  call counts include earlier runs' calls (including two `claude` calls). All 207 receipts verify
  (`python3 -m tf.cli receipts --file .run2/out/receipts.jsonl`). The authorship of the five
  packages comes from `candidates.csv` and `task.toml`, not from those totals.
- An earlier set of five packages (from run 1 and externally authored task agents) was replaced by
  this set and is archived outside the submission (`.run2/out/tasks_legacy5_run2`). Nothing in this
  document describes it.
- 23 candidates were rejected, 15 of them because the tester stage wrote no test file.

## Known limitations and pinned models
- **Models used in the submitted run:** `agy` 1.5.24 (vendor google) for ideas, implementation, tests and G7 attacks; `codex-cli` 0.174.0 (vendor openai) for spec review. Exact model names are whatever the signed-in CLIs used; the CLI versions are in `run_info.json`.
Python repository only (click). Agent CLIs other than Claude Code were configured from vendor docs
and tested with stand-in CLIs only, until a real run proves them. Difficulty is not yet measured by agent solve rates unless the
calibration step is run. Model-generated specs can be ambiguous; the fairness risk is reduced by
spec-only test writing and the repair round, not eliminated.
