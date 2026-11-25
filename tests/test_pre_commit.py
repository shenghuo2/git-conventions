"""Unit and integration tests for template/.githooks/pre-commit."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PRE_COMMIT_HOOK = REPO_ROOT / "template" / ".githooks" / "pre-commit"
CONFIG_TEMPLATE = REPO_ROOT / "template" / ".githooks" / "config.json"


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a git command in repo."""
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        capture_output=True,
        text=True,
    )


def _setup_repo(root: Path, config_override: dict | None = None) -> Path:
    """Create a fresh git repo with managed config.json copied into .githooks/."""
    subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
    _git(root, "config", "--local", "user.name", "Test User")
    _git(root, "config", "--local", "user.email", "test@example.com")
    hooks_dir = root / ".githooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    if config_override is None:
        shutil.copyfile(CONFIG_TEMPLATE, hooks_dir / "config.json")
    else:
        (hooks_dir / "config.json").write_text(json.dumps(config_override), encoding="utf-8")
    return root


def _stage_file(repo: Path, rel: str, content: str | bytes) -> Path:
    """Write content to repo/rel and stage it."""
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_text(content, encoding="utf-8")
    _git(repo, "add", "--", rel)
    return target


def _run_pre_commit(repo: Path) -> subprocess.CompletedProcess[str]:
    """Execute pre-commit hook against repo."""
    return subprocess.run(
        [str(PRE_COMMIT_HOOK)],
        cwd=repo,
        capture_output=True,
        text=True,
    )


class PreCommitHookTests(unittest.TestCase):
    """Test suite for pre-commit hygiene, secret, comment, and toolchain checks."""

    def test_unborn_head_clean_commit_passes(self) -> None:
        """Allow valid staged Python, JSON, and Markdown on an unborn HEAD."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(
                repo,
                "app.py",
                'def greet() -> str:\n    # English comment\n    return "中文问候"\n',
            )
            _stage_file(repo, "data.json", '{"name": "demo"}\n')
            _stage_file(repo, "README.md", "# 中文文档\n")
            res = _run_pre_commit(repo)
            self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_blocks_forbidden_paths_and_allows_env_example(self) -> None:
        """Block secret/artifact paths while permitting .env.example and allow_paths."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(repo, ".env.example", "API_URL=https://example.com\n")
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            for bad_path in (
                ".env",
                ".env.local",
                "TASK_SUMMARY.md",
                "app.db",
                "node_modules/pkg/index.js",
                ".DS_Store",
            ):
                _git(repo, "reset")
                _stage_file(repo, bad_path, "dummy\n")
                res = _run_pre_commit(repo)
                self.assertNotEqual(res.returncode, 0, msg=f"expected block for {bad_path}")

    def test_large_file_limit_and_allow_paths(self) -> None:
        """Block oversized blobs unless matched by large_files.allow_paths."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(
                Path(tmp),
                config_override={
                    "large_files": {
                        "enabled": True,
                        "max_file_bytes": 100,
                        "allow_paths": ["assets/*.bin"],
                    }
                },
            )
            _stage_file(repo, "big.bin", b"x" * 150)
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("exceeds size limit", res.stderr)

            _git(repo, "reset")
            _stage_file(repo, "assets/allowed.bin", b"x" * 150)
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

    def test_conflict_markers_in_code_and_markdown(self) -> None:
        """Block conflict markers in code while permitting ======= separator in Markdown."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(repo, "notes.md", "Title\n" + "=" * 7 + "\nBody\n")
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            _git(repo, "reset")
            _stage_file(repo, "broken.py", "<" * 7 + " HEAD\nx = 1\n")
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("merge conflict marker", res.stderr)

    def test_secret_scanning_redaction_and_allowlist(self) -> None:
        """Detect plaintext secrets, redact stderr output, and honor allow markers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            aws_secret = "AKIA" + "IOSFODNN7REALKEY"
            gh_secret = "ghp_" + "a" * 36
            priv_header = "-----BEGIN RSA " + "PRIVATE KEY-----"
            hardcoded = "mySuperSecretValue123"

            for payload in (
                f'KEY = "{aws_secret}"\n',
                f'TOKEN = "{gh_secret}"\n',
                f'PEM = "{priv_header}"\n',
                f'api_key = "{hardcoded}"\n',
            ):
                _git(repo, "reset")
                _stage_file(repo, "cfg.py", payload)
                res = _run_pre_commit(repo)
                self.assertNotEqual(res.returncode, 0, msg=f"expected secret block for {payload!r}")
                self.assertNotIn(aws_secret, res.stderr)
                self.assertNotIn(gh_secret, res.stderr)
                self.assertNotIn(hardcoded, res.stderr)

            # Allow explicit placeholder and allow-secret marker.
            _git(repo, "reset")
            _stage_file(
                repo,
                "cfg.py",
                f'api_key = "your_example_key_here"\nKEY = "{aws_secret}"  # githooks:allow-secret\n',
            )
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

    def test_english_comments_and_rust_lifetimes(self) -> None:
        """Enforce English comments on added lines without tripping on Rust lifetimes or strings."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            # Python Chinese comment should fail; Chinese string literal should pass.
            _stage_file(repo, "bad.py", "# " + "中文注释" + "\nx = '中文字符串'\n")
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("inline code comments must be in English", res.stderr)

            _git(repo, "reset")
            _stage_file(
                repo,
                "lib.rs",
                "pub fn first<'a>(s: &'a str) -> &'a str {\n"
                "    let c = '\\'';\n"
                "    // Return borrowed slice\n"
                "    s\n"
                "}\n",
            )
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            _git(repo, "reset")
            _stage_file(repo, "bad.rs", "pub fn f<'a>(s: &'a str) -> &'a str {\n    // 中文注释\n    s\n}\n")
            self.assertNotEqual(_run_pre_commit(repo).returncode, 0)

    def test_checks_staged_blob_not_dirty_working_tree(self) -> None:
        """Inspect staged blob content even if the working tree file has later edits."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            py_path = _stage_file(repo, "mod.py", "def ok():\n    return 1\n")
            # Corrupt working tree without staging it.
            py_path.write_text("def broken(:\n", encoding="utf-8")
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            # Now stage broken syntax.
            _stage_file(repo, "mod.py", "def broken(:\n")
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("python syntax error", res.stderr)

    def test_json_and_tsconfig_jsonc_handling(self) -> None:
        """Validate strict JSON while skipping JSONC files like tsconfig.json."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(repo, "tsconfig.json", '{\n  // JSONC comment\n  "compilerOptions": {}\n}\n')
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            _git(repo, "reset")
            _stage_file(repo, "broken.json", '{"a": }\n')
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("invalid JSON", res.stderr)

    def test_shell_and_gofmt_checks(self) -> None:
        """Validate staged shell scripts and Go formatting."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(repo, "run.sh", "#!/usr/bin/env bash\nif true; then\n  echo ok\nfi\n")
            self.assertEqual(_run_pre_commit(repo).returncode, 0)

            _git(repo, "reset")
            _stage_file(repo, "run.sh", "#!/usr/bin/env bash\nif true; then\n")
            self.assertNotEqual(_run_pre_commit(repo).returncode, 0)

            if shutil.which("gofmt"):
                _git(repo, "reset")
                _stage_file(repo, "main.go", "package main\n\nfunc main() {println(1)}\n")
                res = _run_pre_commit(repo)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("gofmt required", res.stderr)

    def test_local_hook_and_custom_commands(self) -> None:
        """Run executable .githooks/pre-commit.local and matching custom_commands."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(
                Path(tmp),
                config_override={
                    "custom_commands": [
                        {
                            "name": "fail-on-txt",
                            "match_globs": ["*.txt"],
                            "command": ["python3", "-c", "import sys; sys.exit(2)"],
                        }
                    ]
                },
            )
            _stage_file(repo, "note.txt", "hello\n")
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("custom command failed (fail-on-txt)", res.stderr)

            _git(repo, "reset")
            _stage_file(repo, "note.md", "# Title\n")
            local_hook = repo / ".githooks" / "pre-commit.local"
            local_hook.write_text("#!/usr/bin/env bash\nexit 3\n", encoding="utf-8")
            os.chmod(local_hook, 0o755)
            res = _run_pre_commit(repo)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("pre-commit.local failed", res.stderr)

    def test_skips_staged_symlink_safely(self) -> None:
        """Do not fail when a symlink pointing outside or to another file is staged."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _setup_repo(Path(tmp))
            _stage_file(repo, "target.txt", "ok\n")
            link = repo / "link.py"
            os.symlink("target.txt", link)
            _git(repo, "add", "link.py")
            self.assertEqual(_run_pre_commit(repo).returncode, 0)


if __name__ == "__main__":
    unittest.main()
