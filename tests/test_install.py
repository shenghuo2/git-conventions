"""Unit and integration tests for scripts/install.py."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SCRIPT = REPO_ROOT / "scripts" / "install.py"


def _run_install(*args: str) -> subprocess.CompletedProcess[str]:
    """Run scripts/install.py with given CLI arguments."""
    return subprocess.run(
        [sys.executable, str(INSTALL_SCRIPT), *args],
        capture_output=True,
        text=True,
    )


def _init_repo(path: Path) -> Path:
    """Initialize a git repo in path."""
    subprocess.run(["git", "init", "-b", "main", str(path)], check=True, capture_output=True)
    return path


class InstallCliTests(unittest.TestCase):
    """Test suite for install, update, doctor, and safety guards."""

    def test_install_sets_local_config_only_and_passes_doctor(self) -> None:
        """Install hooks locally, keep AGENTS idempotent, and pass --doctor."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(Path(tmp))
            res = _run_install(str(repo), "--with-agents", "--with-local-example")
            self.assertEqual(res.returncode, 0, msg=res.stderr)

            for rel in (
                ".githooks/commit-msg",
                ".githooks/pre-commit",
                ".githooks/config.json",
                ".githooks/pre-commit.local.example",
                "AGENTS.md",
            ):
                self.assertTrue((repo / rel).is_file(), msg=f"missing {rel}")

            self.assertTrue(os.access(repo / ".githooks" / "commit-msg", os.X_OK))
            self.assertTrue(os.access(repo / ".githooks" / "pre-commit", os.X_OK))

            local_cfg = subprocess.check_output(
                ["git", "-C", str(repo), "config", "--local", "--get", "core.hooksPath"],
                text=True,
            ).strip()
            self.assertEqual(local_cfg, ".githooks")

            doctor = _run_install(str(repo), "--doctor")
            self.assertEqual(doctor.returncode, 0, msg=doctor.stderr)

    def test_refuses_unmanaged_hook_without_force_and_backs_up_with_force(self) -> None:
        """Protect unmanaged hooks unless --force is supplied (backing up to .bak)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(Path(tmp))
            hooks_dir = repo / ".githooks"
            hooks_dir.mkdir()
            custom_hook = hooks_dir / "pre-commit"
            custom_hook.write_text("#!/bin/sh\necho custom\n", encoding="utf-8")

            blocked = _run_install(str(repo))
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn("unmanaged hook", blocked.stderr)

            forced = _run_install(str(repo), "--force")
            self.assertEqual(forced.returncode, 0, msg=forced.stderr)
            self.assertTrue((hooks_dir / "pre-commit.bak").is_file())
            self.assertIn("echo custom", (hooks_dir / "pre-commit.bak").read_text(encoding="utf-8"))

    def test_update_preserves_custom_config_and_updates_agents_block(self) -> None:
        """Upgrade hooks via --update without clobbering config.json or outer AGENTS text."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(Path(tmp))
            agents = repo / "AGENTS.md"
            agents.write_text(
                "# Repo Intro\n\n<!-- git-conventions:start -->\nOLD\n<!-- git-conventions:end -->\n",
                encoding="utf-8",
            )
            self.assertEqual(_run_install(str(repo)).returncode, 0)
            cfg_path = repo / ".githooks" / "config.json"
            cfg_path.write_text('{"custom_marker": true}\n', encoding="utf-8")

            upd = _run_install(str(repo), "--update")
            self.assertEqual(upd.returncode, 0, msg=upd.stderr)
            self.assertIn("custom_marker", cfg_path.read_text(encoding="utf-8"))
            updated_agents = agents.read_text(encoding="utf-8")
            self.assertIn("# Repo Intro", updated_agents)
            self.assertNotIn("OLD", updated_agents)
            self.assertIn("## Git Commit Conventions", updated_agents)

    def test_doctor_detects_missing_hooks_path_and_bad_json(self) -> None:
        """Report failure in --doctor when local core.hooksPath or config.json is broken."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_repo(Path(tmp))
            self.assertEqual(_run_install(str(repo)).returncode, 0)
            subprocess.run(
                ["git", "-C", str(repo), "config", "--local", "--unset", "core.hooksPath"],
                check=True,
            )
            (repo / ".githooks" / "config.json").write_text("{bad json", encoding="utf-8")
            doctor = _run_install(str(repo), "--doctor")
            self.assertNotEqual(doctor.returncode, 0)
            self.assertIn("core.hooksPath", doctor.stderr)
            self.assertIn("invalid JSON", doctor.stderr)

    def test_dry_run_and_print_agents_and_non_git_error(self) -> None:
        """Verify --dry-run makes no writes, --print-agents outputs snippet, and non-git fails."""
        with tempfile.TemporaryDirectory() as tmp:
            non_git = Path(tmp) / "plain"
            non_git.mkdir()
            self.assertNotEqual(_run_install(str(non_git)).returncode, 0)

            repo = _init_repo(Path(tmp) / "repo")
            dry = _run_install(str(repo), "--dry-run", "--with-agents")
            self.assertEqual(dry.returncode, 0, msg=dry.stderr)
            self.assertFalse((repo / ".githooks").exists())
            self.assertFalse((repo / "AGENTS.md").exists())

            printed = _run_install("--print-agents")
            self.assertEqual(printed.returncode, 0)
            self.assertIn("## Git Commit Conventions", printed.stdout)


if __name__ == "__main__":
    unittest.main()
