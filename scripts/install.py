#!/usr/bin/env python3
"""Install, update, and verify reusable Git conventions and local hooks."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

MANAGED_RE = re.compile(r"^#\s*git-conventions-managed:\s*version=([^\s]+)", re.MULTILINE)
AGENTS_START = "<!-- git-conventions:start -->"
AGENTS_END = "<!-- git-conventions:end -->"

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = REPO_ROOT / "template"
TEMPLATE_HOOKS_DIR = TEMPLATE_DIR / ".githooks"
TEMPLATE_AGENTS_FILE = TEMPLATE_DIR / "AGENTS.git-conventions.md"


def _extract_managed_version(path: Path) -> str | None:
    """Return managed version string if path carries the managed marker, else None."""
    if not path.is_file():
        return None
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:512]
    except OSError:
        return None
    match = MANAGED_RE.search(head)
    return match.group(1) if match else None


def _resolve_git_root(target: Path) -> Path:
    """Resolve the git repository top-level directory for target."""
    if not target.exists():
        raise RuntimeError(f"target path does not exist: {target}")
    proc = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"target is not a git repository: {target}")
    return Path(proc.stdout.strip())


def _get_local_hooks_path(repo_root: Path) -> str | None:
    """Return repository-local core.hooksPath without reading global config."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "config", "--local", "--get", "core.hooksPath"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def _set_local_hooks_path(repo_root: Path, dry_run: bool) -> None:
    """Set core.hooksPath=.githooks strictly in repository-local git config."""
    current = _get_local_hooks_path(repo_root)
    if current == ".githooks":
        print("git config --local core.hooksPath already set to .githooks")
        return
    if dry_run:
        print(f"[dry-run] git -C {repo_root} config --local core.hooksPath .githooks")
        return
    subprocess.run(
        ["git", "-C", str(repo_root), "config", "--local", "core.hooksPath", ".githooks"],
        check=True,
    )
    print("configured git config --local core.hooksPath = .githooks")


def _copy_hook_file(
    src: Path,
    dest: Path,
    *,
    force: bool,
    no_backup: bool,
    dry_run: bool,
) -> None:
    """Copy a managed hook script to dest, protecting unmanaged user hooks."""
    if dest.exists():
        managed_ver = _extract_managed_version(dest)
        if managed_ver is None and not force:
            raise RuntimeError(
                f"refusing to overwrite unmanaged hook {dest}; "
                "re-run with --force to replace it (a .bak copy is kept by default)."
            )
        if managed_ver is None and force and not no_backup:
            bak = dest.with_name(dest.name + ".bak")
            if dry_run:
                print(f"[dry-run] backup {dest} -> {bak}")
            else:
                shutil.copy2(dest, bak)
                print(f"backed up existing hook to {bak}")

    if dry_run:
        print(f"[dry-run] install {dest}")
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    mode = dest.stat().st_mode
    dest.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"installed {dest}")


def _copy_config_file(src: Path, dest: Path, *, overwrite: bool, dry_run: bool) -> None:
    """Copy default config.json unless it already exists and overwrite is False."""
    if dest.exists() and not overwrite:
        print(f"kept existing config {dest}")
        return
    if dry_run:
        print(f"[dry-run] write {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    print(f"wrote {dest}")


def _upsert_agents_block(
    repo_root: Path,
    agents_rel: str,
    *,
    only_if_present: bool,
    dry_run: bool,
) -> None:
    """Insert or update the managed conventions section in target AGENTS file."""
    target = repo_root / agents_rel
    snippet = TEMPLATE_AGENTS_FILE.read_text(encoding="utf-8").strip()
    managed_block = f"{AGENTS_START}\n{snippet}\n{AGENTS_END}"

    if not target.exists():
        if only_if_present:
            return
        if dry_run:
            print(f"[dry-run] create {target} with managed git conventions")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(managed_block + "\n", encoding="utf-8")
        print(f"created {target} with managed git conventions")
        return

    existing = target.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(AGENTS_START) + r".*?" + re.escape(AGENTS_END),
        re.DOTALL,
    )
    if pattern.search(existing):
        updated = pattern.sub(lambda _: managed_block, existing, count=1)
        if updated == existing:
            print(f"{target} managed block already up to date")
            return
        if dry_run:
            print(f"[dry-run] update managed block in {target}")
            return
        target.write_text(updated, encoding="utf-8")
        print(f"updated managed block in {target}")
        return

    if only_if_present:
        return

    separator = "\n\n" if existing.strip() else ""
    new_content = existing.rstrip() + separator + managed_block + "\n"
    if dry_run:
        print(f"[dry-run] append managed block to {target}")
        return
    target.write_text(new_content, encoding="utf-8")
    print(f"appended managed block to {target}")


def _run_doctor(repo_root: Path) -> int:
    """Validate local hook configuration, managed versions, config JSON, and tools."""
    issues: list[str] = []
    warnings: list[str] = []

    hooks_path = _get_local_hooks_path(repo_root)
    if hooks_path != ".githooks":
        issues.append(
            f"local core.hooksPath is {hooks_path!r} (expected '.githooks'). "
            f"Run: git -C {repo_root} config --local core.hooksPath .githooks"
        )

    hooks_dir = repo_root / ".githooks"
    for hook_name in ("commit-msg", "pre-commit"):
        dest = hooks_dir / hook_name
        src = TEMPLATE_HOOKS_DIR / hook_name
        expected_ver = _extract_managed_version(src)
        if not dest.is_file():
            issues.append(f"missing hook file: {dest}")
            continue
        if not os.access(dest, os.X_OK):
            issues.append(f"hook is not executable: {dest}")
        actual_ver = _extract_managed_version(dest)
        if actual_ver is None:
            issues.append(f"hook is not managed by git-conventions: {dest}")
        elif expected_ver and actual_ver != expected_ver:
            warnings.append(
                f"{hook_name} version is {actual_ver} (template is {expected_ver}); "
                "run install.py --update to upgrade."
            )

    cfg_path = hooks_dir / "config.json"
    if not cfg_path.is_file():
        warnings.append(f"missing {cfg_path}; hooks will fall back to built-in defaults.")
    else:
        try:
            parsed = json.loads(cfg_path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                issues.append(f"{cfg_path} must be a JSON object")
        except json.JSONDecodeError as exc:
            issues.append(f"invalid JSON in {cfg_path}: {exc}")

    print(f"Doctor report for {repo_root}:")
    for tool in ("git", "python3", "bash", "gofmt", "ruff"):
        path = shutil.which(tool)
        status = path if path else "not found"
        print(f"  tool {tool}: {status}")

    for warn in warnings:
        print(f"  WARN: {warn}", file=sys.stderr)
    for issue in issues:
        print(f"  FAIL: {issue}", file=sys.stderr)

    if not issues and not warnings:
        print("  OK: all checks passed.")
    elif not issues:
        print("  OK (with warnings).")
    return 1 if issues else 0


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Install, update, or verify reusable Git commit conventions and hooks."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Target git repository path (default: current directory).",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Update managed hooks and any existing managed AGENTS block without overwriting config.json.",
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Check local git config, hook executability/versions, config.json, and available tools.",
    )
    parser.add_argument(
        "--with-agents",
        action="store_true",
        help="Insert or update the managed Git conventions section in AGENTS.md.",
    )
    parser.add_argument(
        "--agents-file",
        default="AGENTS.md",
        help="Target markdown file relative to repo root when updating docs (default: AGENTS.md).",
    )
    parser.add_argument(
        "--with-local-example",
        action="store_true",
        help="Also copy .githooks/pre-commit.local.example into the target repo.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite unmanaged existing hook files (creates .bak backup unless --no-backup).",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not create .bak files when overwriting unmanaged hooks with --force.",
    )
    parser.add_argument(
        "--force-config",
        action="store_true",
        help="Overwrite an existing .githooks/config.json with template defaults.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned actions without modifying any files or git config.",
    )
    parser.add_argument(
        "--print-agents",
        action="store_true",
        help="Print the reusable AGENTS.git-conventions.md snippet and exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.print_agents:
        sys.stdout.write(TEMPLATE_AGENTS_FILE.read_text(encoding="utf-8"))
        return 0

    try:
        repo_root = _resolve_git_root(Path(args.target).resolve())
    except RuntimeError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1

    if args.doctor:
        return _run_doctor(repo_root)

    hooks_dir = repo_root / ".githooks"
    try:
        for hook_name in ("commit-msg", "pre-commit"):
            _copy_hook_file(
                TEMPLATE_HOOKS_DIR / hook_name,
                hooks_dir / hook_name,
                force=args.force,
                no_backup=args.no_backup,
                dry_run=args.dry_run,
            )

        _copy_config_file(
            TEMPLATE_HOOKS_DIR / "config.json",
            hooks_dir / "config.json",
            overwrite=args.force_config and not args.update,
            dry_run=args.dry_run,
        )

        if args.with_local_example:
            ex_dest = hooks_dir / "pre-commit.local.example"
            if args.dry_run:
                print(f"[dry-run] write {ex_dest}")
            else:
                shutil.copyfile(TEMPLATE_HOOKS_DIR / "pre-commit.local.example", ex_dest)
                ex_dest.chmod(ex_dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                print(f"wrote {ex_dest}")

        _set_local_hooks_path(repo_root, dry_run=args.dry_run)

        if args.with_agents:
            _upsert_agents_block(
                repo_root, args.agents_file, only_if_present=False, dry_run=args.dry_run
            )
        elif args.update:
            _upsert_agents_block(
                repo_root, args.agents_file, only_if_present=True, dry_run=args.dry_run
            )
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
