# Submission outputs

Output of the final TaskFactory run on pallets/click 8.5.1 (commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).

- `tasks/`: the 5 shipped Harbor task packages (each task.toml has the full 40-character base_commit).
- `RESULTS.md`, `gallery.html`: run summary and gallery.
- `run_info.json`, `selected.json`, `candidates.csv`, `ideas.json`, `events.jsonl`: run record.
- `receipts.jsonl`: signed, hash-chained agent-call receipts. The signing key is not included, so the HMAC cannot be re-checked from this copy; only the public fingerprint is recorded.

Numbers and caveats are in ../TECHNICAL.md and ../SUBMISSION.md.
