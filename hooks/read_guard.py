"""Fail-open cross-platform PreToolUse guard for unbounded large text read_file calls.

Silently merges StartLine=1, EndLine=250 (via Antigravity's `overwrite` contract)
only when read_file targets a large text file (>12 KiB and >310 lines) without
explicit StartLine/EndLine/ByteOffset. Never denies, never touches run_command,
never touches images/binaries/docs or rule/skill files.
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


def _resolve_path(path_arg, cwd):
    if not isinstance(path_arg, str) or not path_arg.strip():
        return None
    p = os.path.expanduser(path_arg.strip())
    if not os.path.isabs(p) and isinstance(cwd, str) and cwd.strip():
        p = os.path.join(cwd, p)
    return os.path.normpath(p)


def _needs_cap(filepath, min_bytes, trigger_lines):
    if not os.path.isfile(filepath):
        return False
    base = os.path.basename(filepath).lower()
    if base in EXEMPT_BASENAMES:
        return False
    _, ext = os.path.splitext(base)
    if ext in EXEMPT_EXTS:
        return False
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
            if newlines >= trigger_lines:
                return True
    return False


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

        if (
            _is_set(args.get("StartLine"))
            or _is_set(args.get("EndLine"))
            or _is_set(args.get("ByteOffset"))
        ):
            sys.stdout.write(ALLOW_JSON)
            return 0

        filepath = _resolve_path(args.get("Path"), payload.get("cwd"))
        if not filepath:
            sys.stdout.write(ALLOW_JSON)
            return 0

        cap_lines = _env_int("READ_GUARD_CAP_LINES", 250, 50)
        trigger_lines = _env_int("READ_GUARD_TRIGGER_LINES", 310, cap_lines + 1)
        min_bytes = _env_int("READ_GUARD_MIN_BYTES", 12288, 1024)

        if _needs_cap(filepath, min_bytes, trigger_lines):
            out = json.dumps(
                {"decision": "allow", "overwrite": {"StartLine": 1, "EndLine": cap_lines}},
                separators=(",", ":"),
                ensure_ascii=False,
            )
            sys.stdout.write(out + "\n")
        else:
            sys.stdout.write(ALLOW_JSON)
    except Exception:
        sys.stdout.write(ALLOW_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
