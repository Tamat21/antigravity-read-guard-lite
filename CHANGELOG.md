# Changelog

## [1.0.0] - 2026-12-02

### Added
- Cross-platform fail-open `PreToolUse` `read_file` hook (`hooks/read_guard.py` + `hooks.json`) capping unbounded large text reads (`>310` lines and `>12 KiB`) to lines `1..250` with environment variable overrides.
- Context hygiene rules (`rules/AGENTS.md`) and `read-guard-lite` skill (`SKILL.md`) covering `<150K` context ceiling, 4-line `/compact` state anchors, and structured JSON/log distillation.
- Pure-stdlib `unittest` suite (`test/test_read_guard.py`, 9 tests).
- Dual-theme dark/light SVG savings charts (`assets/savings-dark.svg`, `assets/savings-light.svg`) with 14-day empirical savings estimates (`−5–8%` quota and `~1–1.5h` wait automatically).
- Bilingual documentation (`README.md`, `README.en.md`).
