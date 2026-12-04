[Русский](./README.md) | **English**

# antigravity-read-guard-lite

[![Google Antigravity](https://img.shields.io/badge/Google%20Antigravity-Skill%20%26%20Hook-4285F4?style=flat-square)](https://github.com/Tamat21/antigravity-read-guard-lite)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=flat-square)](./LICENSE)
[![CI](https://github.com/Tamat21/antigravity-read-guard-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/Tamat21/antigravity-read-guard-lite/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Tamat21/antigravity-read-guard-lite?style=flat-square)](https://github.com/Tamat21/antigravity-read-guard-lite/releases/latest)
[![Python 3 Stdlib](https://img.shields.io/badge/Python-3%20Stdlib%20Only-3776AB?style=flat-square)](./hooks/read_guard.py)
[![Token Savings](https://img.shields.io/badge/Token%20Savings--5--8%25%20auto%20%7C%20up%20to%20--15%25%20%2Fcompact-1A7F37?style=flat-square)](#real-world-token--time-savings)

**`antigravity-read-guard-lite` is a token-saving skill, `PreToolUse` hook, and plugin for Google Antigravity.** When the agent calls `read_file` on a large text file (`>310` lines and `>12 KiB`) without bounds, with an open-ended `StartLine` (`>350` remaining lines), or with a wide explicit range (`>350` lines such as `1..800`), the hook silently narrows it to a `250`-line window using Antigravity's `overwrite` contract. Temporary tool spill files (`agy-codemode/out-*.txt`, `.system_generated/steps/*/output.txt`) are additionally capped to a `12 KiB` byte budget.

## Real-World Token & Time Savings

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/savings-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="./assets/savings-light.svg">
  <img alt="antigravity-read-guard-lite 14-day token and time savings chart for Google Antigravity" src="./assets/savings-dark.svg" width="100%">
</picture>

Estimated over 14 days from production `gemini-4-neon-xhigh` logs (`2,657` model steps, `471.5M` input tokens, `6.39M` output tokens, `14.4h` pure generation wait, `~$263` API-equivalent).

| Component | Input Tokens | Output Tokens | Quota (API-equiv.) | Wait Time |
| :--- | :--- | :--- | :--- | :--- |
| `read_guard.py` hook (`read_file` >310 lines & >12 KiB -> `1..250`) | `−20–35M` | `~0` | `−2–3% (~$4–7)` | `~15–25 min` |
| Smart range & direct edit rules (`rules/AGENTS.md`) | `−25–40M` | `−0.3–0.5M` | `−3–4% (~$8–12)` | `~35–55 min` |
| Large JSON & log distillation (`rules/AGENTS.md`) | `−10–20M` | `~0` | `−1–1.5% (~$3–4)` | `~10–15 min` |
| **Total automatic (no manual `/compact`)** | **`−55–95M`** | **`−0.3–0.5M`** | **`−5–8% (~$15–22)`** | **`~1–1.5h (−7–10%)`** |
| *Plus manual `/compact` around `150K–200K`* | *extra `−110–150M`* | *`~0`* | *extra `−5–7% (~$15–23)`* | *extra `~1.5–2h`* |

## How the Hook Works

- **Trigger**: `read_file` without `ByteOffset` on a large text file (`>310` lines and `>12 KiB`) when unbounded, open-ended with `>350` remaining lines, or explicitly wider than `350` lines — plus temporary spill files (`agy-codemode/out-*.txt`, `.system_generated/steps/*/output.txt`) exceeding `12 KiB`. Narrow ranges (`<=350` lines) and short tail reads pass untouched.
- **Action**: outputs `{"decision":"allow","overwrite":{"StartLine":1,"EndLine":250}}` (or narrows `EndLine` to `StartLine + 249` / spill byte budget) in the same turn without denying or adding round trips.
- **Safety & exemptions**: always fails open (`{"decision":"allow"}`) on parse/IO errors, skips `SKILL.md`, `GEMINI.md`, `AGENTS.md`, `AGENTS.local.md`, `CLAUDE.md`, media/binary/archive extensions, and files containing NUL bytes in the first `4 KiB`.
- **Environment overrides**: configure via `READ_GUARD_CAP_LINES` (`250`), `READ_GUARD_TRIGGER_LINES` (`310`), `READ_GUARD_MIN_BYTES` (`12288`), `READ_GUARD_MAX_SPAN` (`350`), `READ_GUARD_SPILL_BYTES` (`12288`), or disable with `READ_GUARD_DISABLED=1`.

## Installation

**Requirements:** Google Antigravity and Python 3 (standard library only).

### Global Plugin (Recommended)

**Windows (PowerShell):**

```powershell
$pluginsDir = Join-Path $HOME ".gemini\config\plugins"
New-Item -ItemType Directory -Force -Path $pluginsDir | Out-Null
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git (Join-Path $pluginsDir "read-guard-lite")
Set-Location (Join-Path $pluginsDir "read-guard-lite")
python -m unittest discover -s test -v
```

**macOS / Linux:**

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git ~/.gemini/config/plugins/read-guard-lite
cd ~/.gemini/config/plugins/read-guard-lite
python3 -m unittest discover -s test -v
```

### Workspace Plugin (Per Project)

```bash
mkdir -p .agents/plugins
git clone https://github.com/Tamat21/antigravity-read-guard-lite.git .agents/plugins/read-guard-lite
cd .agents/plugins/read-guard-lite
python3 -m unittest discover -s test -v
```

## Google Antigravity Token-Saving Suite

| Repository | Focus | Verified Impact |
| :--- | :--- | :--- |
| [antigravity-codemode](https://github.com/Tamat21/antigravity-codemode) | QuickJS WASM REPL + lazy MCP gateway | `−24.9%` turns, `−12.6%` quota, `~2.7–4.1h` saved / 10 days |
| [antigravity-lean-coding](https://github.com/Tamat21/antigravity-lean-coding) | Minimal complete diffs + zero re-reads | `−18.6%` cost, `−20.5%` time, `−32.7%` code/test volume |
| [antigravity-read-guard-lite](https://github.com/Tamat21/antigravity-read-guard-lite) | Silent `PreToolUse` `read_file` cap + context rules | `−5–8%` quota & `~1–1.5h` auto (`−10–15%` with `/compact`) |
| [antigravity-ast-grep](https://github.com/Tamat21/antigravity-ast-grep) | Tree-sitter `outline`, AST search & batch codemods (no MCP) | `−35–60` turns, `~8–15M` cache & `~16–30m` / 7 days |
| [antigravity-lean-review](https://github.com/Tamat21/antigravity-lean-review) | On-demand diff review, repo audit (bugs outside diff) & `shortcut:` ledger | `100%` bugs outside diff (vs `78%`), `~5–15m/wk`, zero always-on rule cost |
| [antigravity-cache-shield](https://github.com/Tamat21/antigravity-cache-shield) | Prompt Cache shield (Plan Mode, images `>=150K`, TTL) | `−5.4–7.6%` quota auto (up to `−10.1%` w/ TTL notices) |
| [antigravity-token-audit](https://github.com/Tamat21/antigravity-token-audit) | On-demand session profiler, MCP diet & before/after CLI | Read-only 2s audit, `0` always-on rules, `0` hooks |

For the strongest combined savings, install the full suite: `antigravity-codemode` collapses multi-step loops, `antigravity-lean-coding` cuts redundant reads and rework, `antigravity-read-guard-lite` stops large files from bloating context, `antigravity-ast-grep` replaces full-directory reads and manual cross-file diffs with a local Tree-sitter CLI, and `antigravity-lean-review` runs on-demand quality reviews and repo audits.

## FAQ

**Can this hook block the agent or break reading rule/skill files?**
No. It never emits `"deny"`, always fails open on errors, and explicitly exempts `SKILL.md`, `GEMINI.md`, `AGENTS.md`, `AGENTS.local.md`, `CLAUDE.md`, and binary/media files.

**What happens when the agent actually needs lines past 250?**
Explicit ranged reads (`StartLine`, `EndLine`, or `ByteOffset`) pass straight through untouched.

**Does it work on macOS, Linux, and Windows?**
Yes. `hooks.json` invokes `python -S hooks/read_guard.py || python3 -S hooks/read_guard.py`, and `read_guard.py` exits early if `python` points to Python 2 so `python3` handles it.

## License

[MIT](./LICENSE)
