# Walkthrough video (target 4 min). Record from the finished run: nothing live that can hang.

Everything shown is real output of the submitted run in `.run2/out`. The only thing missing from the
submission is this video's link in SUBMISSION.md (it says `<paste link here>`).

## Before recording (laptop, Windows PowerShell or any terminal)
1. `git pull` the feature branch, or work in the repo you pushed from. You need `.run2/out`, which is not in git: copy the folder from the handoff zip into the repo root.
2. Terminal font 16+, window maximized. PowerShell: `$env:PYTHONUTF8=1`.
3. Open `.run2/out/gallery.html` in a browser tab.
4. Dry-run once: `python scripts/video_demo.py` (press Enter between beats; no model calls, read-only).
5. Recording tool: OBS or Xbox Game Bar (Win+G). Record beat by beat if easier.

## Shot list
| Time | Show | Exact step | Say (short) |
|---|---|---|---|
| 0:00-0:20 | README top | scroll the README | "AI labs need fresh coding tasks whose answers are proven, not guessed. TaskFactory makes them from pallets/click and proves each one with Harbor." |
| 0:20-0:50 | README roles | scroll to the roles | "One model proposes ideas, writes the reference and the tests. A different vendor reviews the spec. Executed tests decide, not the model." |
| 0:50-1:20 | Candidates | `python scripts/video_demo.py candidates` | "35 candidates, 12 passed every gate, we shipped 5. 23 were rejected, 15 of them because the tester wrote no test file." |
| 1:20-2:00 | One task | `python scripts/video_demo.py task` | "The solving agent sees only this instruction. Tests are hidden and run in a separate container. The base commit and category are in task.toml." |
| 2:00-2:40 | Harbor | `python scripts/video_demo.py harbor` | "Official Harbor 0.25. The untouched repo scores 0, the reference scores 1, for all five tasks. 2434 regression tests stay green." |
| 2:40-3:10 | Gallery | the gallery.html tab: variation table | "Five tasks, five behaviour categories, one base commit. Mutants of the references caught: 59 of 74. Wrong solutions caught: 20 of 20." |
| 3:10-3:30 | Receipts | `python scripts/video_demo.py receipts` | "Every agent call is signed and hash-chained. 207 of 207 receipts verify." |
| 3:30-3:50 | Honesty | open TECHNICAL.md at "Authorship of the final five packages" | "Which model did what, and the limits: three references needed one repair round, and three roles share one vendor. It is written down." |
| 3:50-4:00 | Gate | `python scripts/video_demo.py gate` (before the link is filled it shows 104/106, only the video link and placeholder failing) | "Every other rule in the participant guide passes." |

## After recording
Paste the link into SUBMISSION.md (replace `<paste link here>`), then run `python -m tf.submission_check --tasks .run2/out/tasks`. It should say 106/106.

Do not say anything the run did not show. If a number is not in `.run2/out/RESULTS.md` or on screen, leave it out.
