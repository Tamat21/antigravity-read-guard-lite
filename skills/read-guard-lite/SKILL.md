---
name: read-guard-lite
description: Context hygiene and targeted file-reading workflow paired with the silent PreToolUse read_file guard. Use when handling capped large-file reads, preparing /compact anchors in long sessions, or distilling large JSON/log outputs.
---

# Read Guard Lite

Use this workflow alongside the `read-guard-lite` `PreToolUse` hook to keep active context compact (`<150K` tokens) and avoid flooding turns with full-file dumps or raw logs.

## 1. Handling Capped `read_file` Calls

- The `PreToolUse` hook silently caps `read_file` to a `250`-line window (`StartLine..StartLine+249`) whenever it targets a text file over `310` lines and `12 KiB` without bounds, with an open-ended `StartLine` (`>350` remaining lines), or with an explicit range wider than `350` lines (e.g. `1..800`). Narrow ranges (`<=350` lines) and `ByteOffset` reads pass untouched.
- Temporary tool spill files (`agy-codemode/out-*.txt` and `.system_generated/steps/*/output.txt`) are additionally capped by a `12 KiB` byte budget so fat-line dumps cannot flood context even when line count is below `310`.
- After a capped read, locate exact symbol lines first (`rg`, grep, or outline tools), then request targeted `StartLine`/`EndLine` ranges. Never page sequentially through an entire large file block by block unless specifically auditing the whole file.
- For files `<=300` lines, read once in full. When 2–3 needed spots sit within `~200` lines of each other, fetch one contiguous range instead of multiple narrow calls.

## 2. Context Ceiling & `/compact` State Anchor

- Keep active conversations under `~150K–180K` tokens to prevent latency degradation and cache misses.
- Before running `/compact` or moving to a fresh session on a multi-step task, write a 4-line state anchor:
  1. Modified files
  2. Last verified check/command and result
  3. Open issues or blockers (if any)
  4. Exact next step

## 3. Structured Output Distillation

When scripts or Code Mode parse large JSON arrays, tables, or logs, return only:

- Schema / field names
- Item and group counts
- 2–3 representative sample entries
- 100% of error or exception lines

Keep full raw dumps on disk rather than printing large lists into chat.

## 4. Hook Environment Overrides

The hook (`hooks/read_guard.py`) supports optional environment variables without editing code:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `READ_GUARD_CAP_LINES` | `250` | Maximum line window applied on capped reads (min `50`) |
| `READ_GUARD_TRIGGER_LINES` | `310` | Minimum line count before capping normal files (min `cap + 1`) |
| `READ_GUARD_MIN_BYTES` | `12288` | Minimum file size in bytes before counting lines (min `1024`) |
| `READ_GUARD_MAX_SPAN` | `350` | Maximum explicit line span allowed without capping (min `cap`) |
| `READ_GUARD_SPILL_BYTES` | `12288` | Maximum bytes per read on temporary spill files (min `2048`) |
| `READ_GUARD_DISABLED` | unset | Set to `1`, `true`, `yes`, or `on` to bypass capping |
