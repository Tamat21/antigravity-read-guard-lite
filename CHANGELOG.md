# Changelog

## [1.1.1] - 2026-12-05

### Fixed
- Added `agy-codemode/cmd-*.log` to `_is_spill_file()` in `hooks/read_guard.py` so oversized command overflow logs written by `antigravity-codemode` receive the same `12 KiB` byte-budget cap as `out-*.txt` and `steps/*/output.txt`.

## [1.1.0] - 2026-12-04

### Added
- Wide explicit-range and open-ended capping in `hooks/read_guard.py`: explicit `read_file` spans wider than `350` lines (such as `1..800`) or open-ended `StartLine` calls with `>350` remaining lines on large text files (`>12 KiB`, `>310` lines) are now silently narrowed to `250` lines (`StartLine + 249`), while narrow ranges (`<=350` lines), short tail reads, and `ByteOffset` calls pass untouched.
- Byte-budget capping (`12 KiB` default) specifically for temporary tool spill files (`agy-codemode/out-*.txt` and `.system_generated/steps/*/output.txt`), catching fat-line dumps even when total line count is below `310`.
- New environment overrides: `READ_GUARD_MAX_SPAN` (default `350`) and `READ_GUARD_SPILL_BYTES` (default `12288`).
- Expanded `unittest` coverage in `test/test_read_guard.py` (12 tests covering wide ranges, offset spans, tail reads, spill byte caps, and env overrides).

## [1.0.0] - 2026-12-02

### Added
- Cross-platform fail-open `PreToolUse` `read_file` hook (`hooks/read_guard.py` + `hooks.json`) capping unbounded large text reads (`>310` lines and `>12 KiB`) to lines `1..250` with environment variable overrides.
- Context hygiene rules (`rules/AGENTS.md`) and `read-guard-lite` skill (`SKILL.md`) covering `<150K` context ceiling, 4-line `/compact` state anchors, and structured JSON/log distillation.
- Pure-stdlib `unittest` suite (`test/test_read_guard.py`, 9 tests).
- Dual-theme dark/light SVG savings charts (`assets/savings-dark.svg`, `assets/savings-light.svg`) with 14-day empirical savings estimates (`−5–8%` quota and `~1–1.5h` wait automatically).
- Bilingual documentation (`README.md`, `README.en.md`).
