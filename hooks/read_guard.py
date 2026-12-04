"""Fail-open cross-platform PreToolUse guard for oversized text read_file calls.

Silently caps read_file via Antigravity's `overwrite` contract when:
1. Targeting a large text file (>12 KiB and >310 lines) unbounded, open-ended
   with >350 remaining lines, or with an explicit span >350 lines (caps to 250
   lines from StartLine).
2. Targeting a temporary tool spill file (`agy-codemode/out-*.txt` or
   `.system_generated/steps/*/output.txt`) whose requested slice exceeds 12 KiB
   (caps EndLine by byte budget even when the file has few long lines).

Never denies, never touches run_command, ByteOffset reads, narrow targeted
ranges (<=350 lines on normal files), images/binaries/docs, or rule/skill files.
"""

import json
import os
import sys

ALLOW_JSON = '{"decision":"allow"}\n'

EXEMPT_BASENAMES = {
    "skill.md",
    "gemini.md",
    "agents.md",
    "agents.local.md",
    "claude.md",
}

EXEMPT_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".ico", ".svg", ".tif", ".tiff",
    ".pdf", ".mp4", ".mov", ".avi", ".mkv", ".webm", ".mp3", ".wav", ".flac", ".ogg",
    ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".pdb", ".pyc", ".wasm", ".bin", ".dat",
    ".sqlite", ".db", ".docx", ".xlsx", ".pptx",
}


def _env_int(name, default, minimum=1):
    try:
        val = int(os.environ.get(name, "").strip())
        return val if val >= minimum else default
    except Exception:
        return default


def _is_disabled():
    return os.environ.get("READ_GUARD_DISABLED", "").strip().lower() in ("1", "true", "yes", "on")


def _is_set(val):
    if val is None or val is False:
        return False
    if isinstance(val, (int, float)):
        return val > 0
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return False
        try:
            return int(s) > 0
        except Exception:
            return True
    return True


def _parse_pos_int(val):
    if val is None or val is False or val is True:
        return None, False
    if isinstance(val, int):
        return (val, True) if val > 0 else (None, False)
    if isinstance(val, float):
        iv = int(val)
        return (iv, True) if iv > 0 else (None, False)
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None, False
        try:
            iv = int(s)
            return (iv, True) if iv > 0 else (None, False)
        except Exception:
            return None, True  # set but non-numeric -> fail-open
    return None, True


def _resolve_path(path_arg, cwd):
    if not isinstance(path_arg, str) or not path_arg.strip():
        return None
    p = os.path.expanduser(path_arg.strip())
    if not os.path.isabs(p) and isinstance(cwd, str) and cwd.strip():
        p = os.path.join(cwd, p)
    return os.path.normpath(p)


def _is_spill_file(filepath):
    norm = filepath.replace("\\", "/").lower()
    base = os.path.basename(norm)
    if "/agy-codemode/" in norm and (
        (base.startswith("out-") and base.endswith(".txt"))
        or (base.startswith("cmd-") and base.endswith(".log"))
    ):
        return True
    if "/.system_generated/steps/" in norm and base == "output.txt":
        return True
    return False


def _is_exempt_path(filepath):
    if not os.path.isfile(filepath):
        return True
    base = os.path.basename(filepath).lower()
    if base in EXEMPT_BASENAMES:
        return True
    _, ext = os.path.splitext(base)
    if ext in EXEMPT_EXTS:
        return True
    return False


def _exceeds_line_threshold(filepath, min_bytes, needed_lines):
    if os.path.getsize(filepath) <= min_bytes:
        return False
    newlines = 0
    first_chunk = True
    with open(filepath, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            if first_chunk:
                first_chunk = False
                if b"\x00" in chunk[:4096]:
                    return False
            newlines += chunk.count(b"\n")
            if newlines >= needed_lines:
                return True
    return False


def _cap_spill_end_line(filepath, start_line, end_line, cap_lines, max_span, spill_bytes):
    if os.path.getsize(filepath) <= spill_bytes:
        return None

    eff_start = start_line or 1
    cap_end_by_lines = eff_start + cap_lines - 1
    req_wide = (end_line is None) or ((end_line - eff_start + 1) > max_span)
    scan_limit = end_line if (end_line is not None and not req_wide) else None

    line_no = 0
    acc_bytes = 0
    byte_cap_line = None
    has_more_after_cap = False
    first_check = True

    with open(filepath, "rb") as fh:
        for raw_line in fh:
            if first_check:
                first_check = False
                if b"\x00" in raw_line[:4096]:
                    return None
            line_no += 1
            if line_no < eff_start:
                continue

            if byte_cap_line is not None:
                has_more_after_cap = True
                break

            acc_bytes += len(raw_line)
            if acc_bytes > spill_bytes:
                byte_cap_line = max(eff_start, line_no - 1)
                if line_no > byte_cap_line:
                    has_more_after_cap = True
                    break
                continue

            if req_wide and line_no > cap_end_by_lines:
                byte_cap_line = cap_end_by_lines
                has_more_after_cap = True
                break

            if scan_limit is not None and line_no >= scan_limit:
                break

    if byte_cap_line is None:
        return None
    if not has_more_after_cap:
        return None
    if end_line is not None and byte_cap_line >= end_line:
        return None
    return byte_cap_line


def _emit_overwrite(start_was_set, eff_start, new_end):
    overwrite = {"EndLine": new_end} if start_was_set else {"StartLine": eff_start, "EndLine": new_end}
    out = json.dumps(
        {"decision": "allow", "overwrite": overwrite},
        separators=(",", ":"),
        ensure_ascii=False,
    )
    sys.stdout.write(out + "\n")


def main():
    if sys.version_info < (3, 0):
        return 1
    if _is_disabled():
        sys.stdout.write(ALLOW_JSON)
        return 0
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            sys.stdout.write(ALLOW_JSON)
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            sys.stdout.write(ALLOW_JSON)
            return 0
        tc = payload.get("toolCall")
        if not isinstance(tc, dict) or tc.get("name") != "read_file":
            sys.stdout.write(ALLOW_JSON)
            return 0
        args = tc.get("args")
        if not isinstance(args, dict):
            sys.stdout.write(ALLOW_JSON)
            return 0

        if _is_set(args.get("ByteOffset")):
            sys.stdout.write(ALLOW_JSON)
            return 0

        start_line, start_set = _parse_pos_int(args.get("StartLine"))
        end_line, end_set = _parse_pos_int(args.get("EndLine"))
        if (start_set and start_line is None) or (end_set and end_line is None):
            sys.stdout.write(ALLOW_JSON)
            return 0

        eff_start = start_line or 1
        if end_line is not None and end_line < eff_start:
            sys.stdout.write(ALLOW_JSON)
            return 0

        filepath = _resolve_path(args.get("Path"), payload.get("cwd"))
        if not filepath or _is_exempt_path(filepath):
            sys.stdout.write(ALLOW_JSON)
            return 0

        cap_lines = _env_int("READ_GUARD_CAP_LINES", 250, 50)
        trigger_lines = _env_int("READ_GUARD_TRIGGER_LINES", 310, cap_lines + 1)
        min_bytes = _env_int("READ_GUARD_MIN_BYTES", 12288, 1024)
        max_span = _env_int("READ_GUARD_MAX_SPAN", 350, cap_lines)
        spill_bytes = _env_int("READ_GUARD_SPILL_BYTES", 12288, 2048)

        if _is_spill_file(filepath):
            capped_end = _cap_spill_end_line(
                filepath, start_line, end_line, cap_lines, max_span, spill_bytes
            )
            if capped_end is not None:
                _emit_overwrite(start_set, eff_start, capped_end)
            else:
                sys.stdout.write(ALLOW_JSON)
            return 0

        # Normal text files: allow bounded narrow ranges without reading the file.
        if end_line is not None and (end_line - eff_start + 1) <= max_span:
            sys.stdout.write(ALLOW_JSON)
            return 0

        if not start_set and not end_set:
            needed_lines = trigger_lines
        else:
            needed_lines = max(trigger_lines, eff_start + max_span)

        if _exceeds_line_threshold(filepath, min_bytes, needed_lines):
            _emit_overwrite(start_set, eff_start, eff_start + cap_lines - 1)
        else:
            sys.stdout.write(ALLOW_JSON)
    except Exception:
        sys.stdout.write(ALLOW_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
