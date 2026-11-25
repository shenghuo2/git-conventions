# git-conventions Repository Guide

## Structure
- `template/AGENTS.git-conventions.md`: reusable Markdown conventions snippet for target repositories.
- `template/.githooks/`: versioned `commit-msg`, `pre-commit`, `config.json`, and `pre-commit.local.example`.
- `scripts/install.py`: installer, updater, and `--doctor` CLI (Python 3.10+ stdlib only; never touches `--global` git config).
- `tests/`: unit and integration tests (`python3 -m unittest discover -s tests -v`).

## Self-dogfooding
This repository enforces `template/.githooks` locally via `git config --local core.hooksPath template/.githooks`.

<!-- git-conventions:start -->
## Git Commit Conventions

Follow these rules strictly for every commit (never bypass git hooks with `--no-verify`):

### 1. Commit Message Format
- **Format**: `<type>(<scope>): <中文简述>` (`scope` is optional; append `!` before `:` for breaking changes; `Merge ` and `Revert ` headers are exempt).
- **Allowed `type`**:
  - `feat`: new feature
  - `fix`: bug fix
  - `docs`: documentation only
  - `style`: formatting/whitespace with no logic change
  - `refactor`: code restructuring without changing behavior
  - `perf`: performance improvement
  - `test`: adding or updating tests
  - `build`: build system or external dependencies
  - `ci`: CI/CD configuration or scripts
  - `chore`: tooling, config, or maintenance tasks
- **Language**: The subject description MUST be written in **Chinese** (containing Chinese characters), and any commit body SHOULD also be written in **Chinese**. Never append `Co-Authored-By:` or AI-attribution trailers.
- **Scope & Granularity**:
  - Use a concise lowercase module/area name matching `[a-z0-9_/-]+` (e.g., `auth`, `api/orders`, `web/dashboard`); omit `scope` for cross-cutting changes.
  - Keep **one logical change / one module per commit**; split unrelated changes into separate commits.
- **Examples**:
  - `feat(auth): 新增 OAuth2 登录回调与令牌刷新`
  - `fix(api/orders): 修复并发下单时的库存扣减竞态`
  - `refactor(storage): 抽离对象存储客户端初始化逻辑`
  - `docs: 补充本地调试与环境变量说明`

### 2. Staging & Hygiene Rules
- **Never stage**:
  - Runtime data, local secrets/credentials, plaintext keys/tokens, or generated/oversized artifacts (`*.db`, `*.sqlite*`, `*.log`, `.env*` except `.env.example`/`.env.sample`/`.env.template`, `*.pem`, `*.key`, `id_rsa`, `id_ed25519`, `node_modules/`, `.venv/`);
  - Temporary summary/report files (e.g., `*_SUMMARY.md`);
  - Merge conflict markers or unrelated unstaged edits in the working tree.
- **Code & comment hygiene** (on added/modified lines):
  - Keep inline code comments and log messages in **English** (adjust via `.githooks/config.json` if a repo explicitly uses another convention).
  - Update relevant docs and tests whenever public behavior, config, or APIs change.

### 3. Pre-Commit Verification
Before running `git commit`:
1. Run the project's formatter and linter on all staged/modified files and resolve all errors.
2. Run relevant unit/integration tests covering the changed modules.
3. Inspect `git status` and `git diff --cached` to confirm only intended files are staged.

### 4. Local Hook Enforcement
Versioned hooks live in `.githooks/`. Enable them in any fresh clone with:

```sh
git config --local core.hooksPath .githooks
```

- `.githooks/commit-msg`: rejects `Co-Authored-By:` and AI-attribution trailers, enforces `^(feat|fix|docs|style|refactor|perf|test|build|ci|chore)(\([a-z0-9_/-]+\))?!?: .+$` (exempting `Merge ` and `Revert `), and requires Chinese characters (`[\u4e00-\u9fff]`) in the subject description.
- `.githooks/pre-commit`: blocks forbidden paths, `*_SUMMARY.md`, oversized files, merge conflict markers, and plaintext secrets; enforces English inline code comments on staged added/modified lines; validates staged blobs with project toolchains (`python`, `ruff`, `gofmt`, `bash -n`, `json`) and optional `.githooks/pre-commit.local` / `custom_commands`.
- `.githooks/config.json`: declarative project configuration for customizing scopes, ignored paths, file-size limits, comment rules, and custom checks.
<!-- git-conventions:end -->
