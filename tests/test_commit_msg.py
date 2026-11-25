"""Unit and integration tests for template/.githooks/commit-msg."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMMIT_MSG_HOOK = REPO_ROOT / "template" / ".githooks" / "commit-msg"


def _init_git_repo(root: Path, config: dict | None = None) -> None:
    """Initialize a minimal git repository with optional .githooks/config.json."""
    subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
    if config is not None:
        hooks_dir = root / ".githooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)
        (hooks_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


def _run_commit_msg(repo: Path, message: str) -> subprocess.CompletedProcess[str]:
    """Run the commit-msg hook inside repo against a temporary COMMIT_EDITMSG file."""
    msg_file = repo / "COMMIT_EDITMSG"
    msg_file.write_text(message, encoding="utf-8")
    return subprocess.run(
        [str(COMMIT_MSG_HOOK), str(msg_file)],
        cwd=repo,
        capture_output=True,
        text=True,
    )


class CommitMsgHookTests(unittest.TestCase):
    """Test suite for commit-msg validation rules."""

    def test_valid_subjects_with_comments_and_scissors(self) -> None:
        """Accept valid Chinese Conventional Commits and strip git comments/scissors."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            valid_messages = [
                "feat(auth): 新增 OAuth2 登录回调与令牌刷新",
                "fix(api/orders)!: 修复并发下单时的库存扣减竞态",
                "docs: 补充本地调试与环境变量说明\n\n# Please enter the commit message\n"
                "# ------------------------ >8 ------------------------\n"
                "Co-Authored-By: should-be-ignored-below-scissors",
            ]
            for msg in valid_messages:
                res = _run_commit_msg(repo, msg)
                self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_rejects_invalid_format_or_missing_chinese(self) -> None:
        """Reject empty, non-conventional, or English-only commit subjects."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            invalid_messages = [
                "",
                "# only comments\n",
                "feat(auth): add login callback",
                "unknown(auth): 新增功能",
                "feat(UPPER): 新增功能",
                "feat:missing space after colon 中文",
            ]
            for msg in invalid_messages:
                res = _run_commit_msg(repo, msg)
                self.assertNotEqual(res.returncode, 0, msg=f"unexpected pass for {msg!r}")

    def test_forbids_ai_trailers_even_on_merge_or_revert(self) -> None:
        """Reject Co-Authored-By and AI trailers across normal and exempt headers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            blocked = [
                "feat: 新增功能\n\nCo-Authored-By: Bot <bot@example.com>",
                "Merge branch 'main'\n\nCo-authored-by: Bot <bot@example.com>",
                "docs: 更新说明\n\nGenerated-By: Tool",
                "fix: 修复问题\n\nAI-Assisted-By: Model",
            ]
            for msg in blocked:
                res = _run_commit_msg(repo, msg)
                self.assertNotEqual(res.returncode, 0, msg=f"expected failure for {msg!r}")

    def test_exempts_clean_merge_and_revert(self) -> None:
        """Allow standard Merge and Revert commit headers without trailers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            for msg in ("Merge branch 'feature/login' into main", 'Revert "feat: 测试回滚"'):
                res = _run_commit_msg(repo, msg)
                self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_config_overrides_scopes_length_and_body(self) -> None:
        """Enforce allowed_scopes, max_subject_length, and require_chinese_body."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(
                repo,
                config={
                    "commit_msg": {
                        "allowed_scopes": ["core", "cli"],
                        "max_subject_length": 25,
                        "require_chinese_body": True,
                    }
                },
            )
            self.assertEqual(_run_commit_msg(repo, "feat(core): 新增核心模块").returncode, 0)
            self.assertNotEqual(_run_commit_msg(repo, "feat(web): 新增前端模块").returncode, 0)
            self.assertNotEqual(
                _run_commit_msg(repo, "feat(core): 这是一个明显超过二十五个字符限制的标题").returncode,
                0,
            )
            self.assertNotEqual(
                _run_commit_msg(repo, "feat(core): 新增核心\n\nEnglish body only").returncode,
                0,
            )
            self.assertEqual(
                _run_commit_msg(repo, "feat(core): 新增核心\n\n补充中文正文说明").returncode,
                0,
            )


if __name__ == "__main__":
    unittest.main()
