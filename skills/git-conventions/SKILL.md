---
name: git-conventions
description: Install, customize, upgrade, diagnose, or follow the repository-level Chinese Conventional Commits and mandatory local Git hook guardrails (commit-msg + pre-commit). Use when setting up Git commit conventions in a repository, updating managed .githooks scripts, tailoring .githooks/config.json for a codebase, troubleshooting hook failures, or committing changes in any repo protected by git-conventions.
---

# Git Conventions Skill

Use this skill to deploy, configure, maintain, or comply with repository-level Git commit conventions and local hook enforcement (`commit-msg` + `pre-commit`).

## When to Use

- Onboarding a repository to `git-conventions` (`commit-msg`, `pre-commit`, `.githooks/config.json`, and `AGENTS.md` / `CLAUDE.md`).
- Upgrading managed `.githooks/` files or diagnosing setup issues (`--update`, `--doctor`).
- Customizing `.githooks/config.json` or `.githooks/pre-commit.local` for a project's language/toolchain.
- Fixing `pre-commit` or `commit-msg` failures during `git commit` without bypassing hooks.

## Locating the Installer

1. If this skill lives inside a full checkout of `git-conventions`, use the sibling script at `../../scripts/install.py` (resolved relative to this `SKILL.md`).
2. If only the skill file is installed (for example under `~/.agents/skills/` or `.agents/skills/`), clone `https://github.com/shenghuo2/git-conventions.git` into a temporary directory (`/tmp/git-conventions`) to run `scripts/install.py`, and clean up the temporary clone afterward if desired.

Never pass `--global` to `git config`; `install.py` sets `git config --local core.hooksPath .githooks` strictly on the target repository.

## Installing & Customizing Workflow

1. **Inspect the target repository first**:
   - Check `git -C <target> status -s`, any existing `.githooks/` directory, and whether the repo documents agent instructions in `AGENTS.md` or `CLAUDE.md`.
   - Identify the repository's primary languages, formatters/linters (`ruff`, `gofmt`, `tsc`, `pytest`), and build/runtime artifact paths.
2. **Preview before writing**:
   ```bash
   python3 <path-to-install.py> <target> --with-agents --dry-run
   ```
   - Pass `--agents-file CLAUDE.md` if the repository uses `CLAUDE.md` instead of `AGENTS.md`.
   - If unmanaged `.githooks/commit-msg` or `.githooks/pre-commit` already exist, stop and check their logic before replacing; migrate project-specific checks into `.githooks/pre-commit.local` rather than blindly passing `--force`.
3. **Install locally**:
   ```bash
   python3 <path-to-install.py> <target> --with-agents
   ```
   - Add `--with-local-example` when the repository needs custom shell checks in `.githooks/pre-commit.local`.
4. **Tailor `.githooks/config.json` minimally**:
   - Prefer additive keys (`extra_forbidden_prefixes`, `extra_forbidden_suffixes`, `allow_paths`, `ignore_paths`) instead of duplicating built-in defaults.
   - Set `commit_msg.allowed_scopes` when the project wants strict module scopes, or `commit_msg.require_chinese_body: true` if multi-line bodies must also be Chinese.
   - Configure `english_comments.ignore_paths` (or `english_comments.enabled: false`) only if the repository intentionally allows non-English inline comments in specific directories.
   - Add `custom_commands` entries (e.g., `go vet ./...`, `tsc --noEmit`) matching `match_globs` for staged files.
5. **Verify installation**:
   ```bash
   python3 <path-to-install.py> <target> --doctor
   ```
   Confirm `core.hooksPath` is `.githooks`, hooks are executable and version-matched, and `config.json` parses cleanly.

## Complying & Troubleshooting During Commits

- **Strict no-bypass rule**: Never use `git commit --no-verify` or `-n`, and never unset `core.hooksPath`.
- **Format & trailer rules (`commit-msg`)**:
  - Format: `<type>(<scope>): <中文简述>` (`scope` optional, `[a-z0-9_/-]+`; `!` before `:` for breaking changes).
  - Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`.
  - Subject description must contain Chinese characters.
  - Never include `Co-Authored-By:`, `Generated-By:`, or `AI-Assisted-By:` trailers (forbidden even on `Merge ` / `Revert ` commits).
- **Staged-blob inspection (`pre-commit`)**:
  - `pre-commit` inspects staged index blobs (`git show :<path>`) and staged diffs (`git diff --cached`), not unstaged working-tree edits. After fixing a file, re-run `git add <path>` before retrying `git commit`.
  - Never stage runtime artifacts, `.env*` (except `.env.example`/`.env.sample`/`.env.template`/`.env.schema`), `*_SUMMARY.md`, or unrelated unstaged edits.
  - For legitimate test fixtures or documentation examples that trigger secret patterns, replace values with explicit placeholders (`example`, `sample`, `your_...`) or add `githooks:allow-secret` to that specific line's comment rather than disabling `secrets.enabled`.
  - Keep inline code comments on added/modified lines in English unless the repo's `.githooks/config.json` explicitly disables or ignores that path.
