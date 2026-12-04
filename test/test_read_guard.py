import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_SCRIPT = REPO_ROOT / "hooks" / "read_guard.py"
HOOKS_JSON = REPO_ROOT / "hooks.json"


def run_hook(stdin_text, extra_env=None):
    env = os.environ.copy()
    for key in (
        "READ_GUARD_DISABLED",
        "READ_GUARD_CAP_LINES",
        "READ_GUARD_TRIGGER_LINES",
        "READ_GUARD_MIN_BYTES",
        "READ_GUARD_MAX_SPAN",
        "READ_GUARD_SPILL_BYTES",
    ):
        env.pop(key, None)
    if extra_env:
        env.update({k: str(v) for k, v in extra_env.items()})
    return subprocess.run(
        [sys.executable, "-S", str(HOOK_SCRIPT)],
        input=stdin_text,
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=5,
    )


def make_payload(file_path, extra_args=None, tool_name="read_file", cwd=None):
    args = {"Path": str(file_path)}
    if extra_args:
        args.update(extra_args)
    payload = {"toolCall": {"name": tool_name, "args": args}}
    if cwd is not None:
        payload["cwd"] = str(cwd)
    return json.dumps(payload)


class ReadGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="read-guard-test-")
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_lines(self, name, count, line_text="x" * 50):
        target = self.tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        content = "".join(f"{i:04d}: {line_text}\n" for i in range(1, count + 1))
        target.write_text(content, encoding="utf-8")
        return target

    def test_caps_large_unbounded_text_file(self):
        big = self._write_lines("large.txt", 400)
        res = run_hook(make_payload(big))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(
            json.loads(res.stdout),
            {"decision": "allow", "overwrite": {"StartLine": 1, "EndLine": 250}},
        )

    def test_allows_narrow_explicit_ranges_and_byte_offset(self):
        big = self._write_lines("large.txt", 400)
        for extra in (
            {"StartLine": 1, "EndLine": 350},
            {"StartLine": 200},
            {"StartLine": 300, "EndLine": 800},
            {"EndLine": 100},
            {"ByteOffset": 10},
        ):
            with self.subTest(extra=extra):
                res = run_hook(make_payload(big, extra_args=extra))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_caps_wide_explicit_ranges_and_open_ended_reads(self):
        huge = self._write_lines("huge.rs", 1000)
        cases = [
            ({"StartLine": 1, "EndLine": 800}, {"EndLine": 250}),
            ({"StartLine": 100, "EndLine": 800}, {"EndLine": 349}),
            ({"StartLine": 1}, {"EndLine": 250}),
            ({"StartLine": 50}, {"EndLine": 299}),
            ({"EndLine": 800}, {"StartLine": 1, "EndLine": 250}),
        ]
        for extra, expected_overwrite in cases:
            with self.subTest(extra=extra):
                res = run_hook(make_payload(huge, extra_args=extra))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(
                    json.loads(res.stdout),
                    {"decision": "allow", "overwrite": expected_overwrite},
                )

    def test_caps_spill_files_by_byte_budget(self):
        # 50 fat lines x ~800 bytes (~40 KiB) — below 310 lines, still capped for spill files
        spill_cm = self._write_lines("agy-codemode/out-1796192462287-4un4ju.txt", 50, line_text="x" * 794)
        spill_cmd = self._write_lines("agy-codemode/cmd-1796192462287-ab12cd.log", 50, line_text="w" * 794)
        spill_step = self._write_lines(".system_generated/steps/9/output.txt", 50, line_text="y" * 794)

        for path in (spill_cm, spill_cmd, spill_step):
            with self.subTest(path=str(path), mode="unbounded"):
                res = run_hook(make_payload(path))
                self.assertEqual(res.returncode, 0)
                data = json.loads(res.stdout)
                self.assertEqual(data["decision"], "allow")
                self.assertEqual(data["overwrite"]["StartLine"], 1)
                self.assertLessEqual(data["overwrite"]["EndLine"], 16)
                self.assertGreaterEqual(data["overwrite"]["EndLine"], 14)

            with self.subTest(path=str(path), mode="wide_1_800"):
                res = run_hook(make_payload(path, extra_args={"StartLine": 1, "EndLine": 800}))
                self.assertEqual(res.returncode, 0)
                data = json.loads(res.stdout)
                self.assertEqual(data["decision"], "allow")
                self.assertNotIn("StartLine", data["overwrite"])
                self.assertLessEqual(data["overwrite"]["EndLine"], 16)

            with self.subTest(path=str(path), mode="small_slice_allowed"):
                res = run_hook(make_payload(path, extra_args={"StartLine": 1, "EndLine": 5}))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

        # Single-line giant spill file cannot be reduced by EndLine -> allow without useless rewrite
        single_line = self._write_lines("agy-codemode/out-single.txt", 1, line_text="z" * 20000)
        res = run_hook(make_payload(single_line))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_max_span_and_spill_bytes_env_overrides(self):
        huge = self._write_lines("env_huge.py", 600)
        res = run_hook(
            make_payload(huge, extra_args={"StartLine": 1, "EndLine": 450}),
            extra_env={"READ_GUARD_MAX_SPAN": "500"},
        )
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

        spill = self._write_lines("agy-codemode/out-env.txt", 30, line_text="a" * 500)
        res_spill = run_hook(
            make_payload(spill),
            extra_env={"READ_GUARD_SPILL_BYTES": "4096"},
        )
        self.assertEqual(res_spill.returncode, 0)
        data = json.loads(res_spill.stdout)
        self.assertEqual(data["overwrite"]["StartLine"], 1)
        self.assertLessEqual(data["overwrite"]["EndLine"], 8)

    def test_allows_small_or_short_files(self):
        short_but_wide = self._write_lines("short.txt", 200, line_text="a" * 100)
        long_but_tiny = self._write_lines("tiny.txt", 400, line_text="x")
        for path in (short_but_wide, long_but_tiny):
            with self.subTest(path=path.name):
                res = run_hook(make_payload(path))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_exempt_basenames(self):
        for name in ("SKILL.md", "GEMINI.md", "AGENTS.md", "AGENTS.local.md", "CLAUDE.md"):
            with self.subTest(name=name):
                doc = self._write_lines(name, 400)
                res = run_hook(make_payload(doc))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_exempt_extensions_and_binary_nul(self):
        for name in ("img.png", "doc.pdf", "mod.wasm"):
            with self.subTest(name=name):
                bin_file = self._write_lines(name, 400)
                res = run_hook(make_payload(bin_file))
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

        nul_file = self.tmp_path / "binary_with_nul.txt"
        nul_file.write_bytes((b"line\x00" + b"a" * 50 + b"\n") * 400)
        res = run_hook(make_payload(nul_file))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_fail_open_on_other_tools_and_malformed_input(self):
        big = self._write_lines("large.txt", 400)
        cases = [
            make_payload(big, tool_name="run_command"),
            make_payload(self.tmp_path / "does_not_exist.txt"),
            "",
            "{not-valid-json",
        ]
        for raw in cases:
            with self.subTest(raw=raw[:40]):
                res = run_hook(raw)
                self.assertEqual(res.returncode, 0)
                self.assertEqual(json.loads(res.stdout), {"decision": "allow"})

    def test_relative_path_resolved_against_cwd(self):
        self._write_lines("sub/large.py", 400)
        res = run_hook(make_payload("sub/large.py", cwd=self.tmp_path))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(
            json.loads(res.stdout),
            {"decision": "allow", "overwrite": {"StartLine": 1, "EndLine": 250}},
        )

    def test_env_overrides_and_disable(self):
        med = self._write_lines("med.txt", 150)
        res = run_hook(
            make_payload(med),
            extra_env={
                "READ_GUARD_CAP_LINES": "100",
                "READ_GUARD_TRIGGER_LINES": "120",
                "READ_GUARD_MIN_BYTES": "1024",
            },
        )
        self.assertEqual(res.returncode, 0)
        self.assertEqual(
            json.loads(res.stdout),
            {"decision": "allow", "overwrite": {"StartLine": 1, "EndLine": 100}},
        )

        disabled = run_hook(
            make_payload(med),
            extra_env={
                "READ_GUARD_CAP_LINES": "100",
                "READ_GUARD_TRIGGER_LINES": "120",
                "READ_GUARD_MIN_BYTES": "1024",
                "READ_GUARD_DISABLED": "1",
            },
        )
        self.assertEqual(disabled.returncode, 0)
        self.assertEqual(json.loads(disabled.stdout), {"decision": "allow"})

    def test_hooks_json_valid_and_smoke(self):
        data = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
        entries = data["read-guard-lite"]["PreToolUse"]
        self.assertEqual(entries[0]["matcher"], "read_file")
        self.assertEqual(entries[0]["hooks"][0]["type"], "command")
        self.assertGreater(entries[0]["hooks"][0]["timeout"], 0)
        res = run_hook(make_payload(self._write_lines("smoke.txt", 400)))
        self.assertEqual(res.returncode, 0)
        self.assertEqual(
            json.loads(res.stdout),
            {"decision": "allow", "overwrite": {"StartLine": 1, "EndLine": 250}},
        )


if __name__ == "__main__":
    unittest.main()
