# RTK (Rust Token Killer) — CLI Output Compression

RTK is installed and configured as a transparent proxy for the following commands:

| Command | Behavior | Original Access |
|---------|----------|----------------|
| `git` | Auto-compressed via `rtk git` | Use `raw-git` |
| `cargo` | Auto-compressed via `rtk cargo` | Use `raw-cargo` |
| `pytest` | Auto-compressed via `rtk pytest` | Use `raw-pytest` |
| `npm` | Auto-compressed via `rtk npm` | Use `raw-npm` |

## What This Means

- **Compressed output is normal.** When you run `git status`, `cargo test`, etc., the output you see has been filtered: noise removed, repeated lines collapsed, passing tests summarized. All key information (error messages, changed files, failed tests) is preserved.
- **If you need the full raw output**, use the `raw-` prefix (e.g., `raw-git diff`, `raw-cargo test`).
- **RTK analytics**: run `rtk gain` to see token savings.

## Why

RTK reduces token consumption by 60-90% on CLI command output, keeping more context window space for actual code reasoning. It is installed as a companion to LLM-Router (which handles HTTP-level message compression).
