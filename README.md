# git-conventions

一套零第三方依赖（Python 3.10+ 标准库）的仓库级 Git 提交规范与本地强校验钩子模板（`commit-msg` + `pre-commit` + 声明式 `.githooks/config.json`）。

通过单条安装脚本部署到任意 Git 仓库并严格写入 `--local core.hooksPath`，在不修改全局 Git 配置的前提下，把提交格式、防泄密、暂存区卫生、行内英文注释与暂存 Blob 静态检查固化到每次 `git commit` 中。

---

## 使用指南（Usage）

### 效果一览：提交拦截与放行示例

接入后，每次执行 `git commit` 都会先由 `.githooks/pre-commit` 校验暂存区内容，再由 `.githooks/commit-msg` 校验提交信息：

```bash
# 1. 提交前拦截：误暂存 .env、硬编码密钥或中文行内注释
$ git commit -m "feat(auth): 新增登录校验"
pre-commit checks failed:
  - forbidden staged path: .env (forbidden environment secret file (.env))
  - potential secret in staged cfg.py:3: AWS access key (AKIA***)
  - inline code comments must be in English (app.py:2): 中文注释

# 2. 提交信息拦截：缺少中文简述或包含 AI 署名 trailer
$ git commit -m "feat(auth): add login callback"
commit-msg: subject description must contain Chinese characters: 'feat(auth): add login callback'
Expected format: <type>(<scope>): <中文简述> (scope optional)
Allowed types: feat, fix, docs, style, refactor, perf, test, build, ci, chore
Examples:
  feat(auth): 新增 OAuth2 登录回调与令牌刷新
  docs: 补充本地调试与环境变量说明

# 3. 合规提交直接放行
$ git commit -m "feat(auth): 新增 OAuth2 登录回调与令牌刷新"
[main 9a1b2c3] feat(auth): 新增 OAuth2 登录回调与令牌刷新
 2 files changed, 48 insertions(+)
```

---

### 场景 1：首次接入到目标仓库

1. **先用 `--dry-run` 预览变更**（不会写入文件或修改 Git 配置）：

   ```bash
   python3 /path/to/git-conventions/scripts/install.py /path/to/target-repo --with-agents --dry-run
   ```

2. **正式安装到目标仓库**：

   ```bash
   python3 /path/to/git-conventions/scripts/install.py /path/to/target-repo --with-agents
   ```

   脚本会在目标仓库执行以下动作：
   - 复制受管钩子 `.githooks/commit-msg`、`.githooks/pre-commit` 并赋予可执行权限（`chmod +x`）；
   - 生成默认配置 `.githooks/config.json`（若已存在则保留原文件）；
   - 执行 `git -C /path/to/target-repo config --local core.hooksPath .githooks`（**绝不修改 `--global` 配置**）；
   - 因指定了 `--with-agents`，在目标仓库的 `AGENTS.md` 中以 `<!-- git-conventions:start -->` 和 `<!-- git-conventions:end -->` 标记幂等插入规范段落（可用 `--agents-file CONTRIBUTING.md` 指定其他文档，或加 `--with-local-example` 一并复制 `.githooks/pre-commit.local.example`）。

3. **已有自定义钩子时的保护机制**：
   - 若目标仓库已存在未带 `# git-conventions-managed:` 标记的同名钩子，脚本会拒绝覆盖并报错退出；
   - 确认接管时追加 `--force`，脚本默认将原文件备份为 `<hook>.bak`（附加 `--no-backup` 可跳过备份）。

4. **团队成员在新克隆中启用**：
   - Git 不会随 `git clone` 自动生效 `.githooks/`，新克隆仓库后在根目录执行一次即可：

   ```bash
   git config --local core.hooksPath .githooks
   ```

---

### 场景 2：日常提交与规范速查

#### 提交信息格式

```text
<type>(<scope>): <中文简述>
```

- `scope` 为可选项，需使用小写模块/路径名，匹配 `[a-z0-9_/-]+`（如 `auth`、`api/orders`、`web/dashboard`）；
- 破坏性变更可在 `:` 前追加 `!`（如 `feat(api)!: 调整鉴权响应结构`）；
- `Merge ` 与 `Revert ` 开头的提交主题自动豁免格式校验，但仍禁止任何 `Co-Authored-By:` / `Generated-By:` / `AI-Assisted-By:` trailer。

| `type` | 适用场景 | `type` | 适用场景 |
| --- | --- | --- | --- |
| `feat` | 新增功能 | `perf` | 性能优化 |
| `fix` | 修复缺陷 | `test` | 新增或更新测试 |
| `docs` | 仅文档变更 | `build` | 构建系统或外部依赖变更 |
| `style` | 格式/空白调整，无逻辑变化 | `ci` | CI/CD 配置或脚本变更 |
| `refactor` | 代码重构，不改变外部行为 | `chore` | 工具链、配置或杂项维护 |

#### 暂存区 Blob 隔离校验与合规例外

- **仅检查已暂存内容**：`pre-commit` 通过 `git show :<path>` 与 `git diff --cached` 直接读取暂存区 Blob 与新增/修改行。你在工作区未暂存的草稿修改既不会触发误报，也无法掩盖暂存区里的错误。
- **合理豁免误报**：
  - 单行测试/示例伪密钥误报：在该行末尾注释中添加 `githooks:allow-secret` 或 `pragma: allowlist secret`；
  - 特定路径豁免：在 `.githooks/config.json` 中配置 `staging.allow_paths`、`large_files.allow_paths`、`secrets.ignore_paths` 或 `english_comments.ignore_paths`。

---

### 场景 3：按项目定制规则（`.githooks/config.json`）

`.githooks/config.json` 采用**深度合并 + 增量扩展**机制：未声明的字段自动继承内置默认值；建议优先使用 `extra_forbidden_*`、`allow_paths`、`ignore_paths` 进行增量调整，而无需复制整份默认配置。

以下为 4 个常见项目定制片段（按需写入目标仓库的 `.githooks/config.json`）：

1. **限制允许的 `scope`、主题长度，并强制正文写中文**：

   ```json
   {
     "commit_msg": {
       "allowed_scopes": ["core", "cli", "docs"],
       "max_subject_length": 72,
       "require_chinese_body": true
     }
   }
   ```

2. **部分目录豁免英文注释检查，或整仓关闭行内英文注释限制**：

   ```json
   {
     "english_comments": {
       "enabled": true,
       "ignore_paths": ["scripts/legacy/**", "examples/**"]
     }
   }
   ```

   > 若目标仓库允许中文代码注释，将 `"enabled": false` 即可。

3. **调整语言工具链策略与 JSONC 忽略路径**：

   ```json
   {
     "toolchain": {
       "python": {
         "ast_check": true,
         "ruff": "always",
         "missing_tool": "error"
       },
       "go": {
         "gofmt": "auto",
         "missing_tool": "warn"
       }
     }
   }
   ```

   - `ruff` 支持 `"auto"`（仅当项目存在 `.venv/bin/ruff`、`ruff.toml`/`.ruff.toml` 或 `pyproject.toml` 中的 `[tool.ruff]` 时运行）、`"always"` 或 `"off"`；
   - `missing_tool` 支持 `"warn"`（打印警告并放行）、`"error"`（阻塞提交）或 `"ignore"`。

4. **按暂存文件通配符触发项目命令（`custom_commands`）**：

   ```json
   {
     "custom_commands": [
       {
         "name": "go vet",
         "match_globs": ["*.go", "**/*.go"],
         "command": ["go", "vet", "./..."]
       }
     ]
   }
   ```

---

### 场景 4：编写项目专属扩展钩子（`.githooks/pre-commit.local`）

当 `custom_commands` 的单条命令不足以表达逻辑（例如需要遍历暂存文件、注入 `SDKROOT` 环境变量或按子目录调用 `tsc`/`pytest`）时，使用 `.githooks/pre-commit.local`：

```bash
# 如安装时未加 --with-local-example，可从模板仓库复制一份示例
cp /path/to/git-conventions/template/.githooks/pre-commit.local.example .githooks/pre-commit.local
chmod +x .githooks/pre-commit.local
```

只要 `.githooks/pre-commit.local` 存在且具备可执行权限，`pre-commit` 会在内置检查和 `custom_commands` 之后于仓库根目录执行它，并在退出码非 0 时阻断提交。完整示例见 [`template/.githooks/pre-commit.local.example`](template/.githooks/pre-commit.local.example)。

---

### 场景 5：升级、体检与导出规范片段

1. **升级已安装仓库的受管脚本**：

   ```bash
   python3 /path/to/git-conventions/scripts/install.py /path/to/target-repo --update
   ```

   `--update` 仅更新受管钩子（`commit-msg`、`pre-commit`）以及 `AGENTS.md` 中已存在的托管起止块，**不会覆盖**项目的 `.githooks/config.json` 与 `.githooks/pre-commit.local`。

2. **运行环境与配置体检（`--doctor`）**：

   ```bash
   $ python3 /path/to/git-conventions/scripts/install.py /path/to/target-repo --doctor
   Doctor report for /path/to/target-repo:
     tool git: /usr/bin/git
     tool python3: /usr/bin/python3
     tool bash: /bin/bash
     tool gofmt: /opt/homebrew/bin/gofmt
     tool ruff: not found
     OK: all checks passed.
   ```

   `--doctor` 会核查 `--local core.hooksPath` 是否为 `.githooks`、钩子文件是否存在且可执行、受管版本是否与模板一致、`config.json` 是否为合法 JSON，并列出本机可用工具链；发现阻塞问题时返回非 0 退出码。

3. **直接导出规范 Markdown 片段**：

   ```bash
   python3 /path/to/git-conventions/scripts/install.py --print-agents
   ```

#### `scripts/install.py` 完整参数表

| 参数 | 说明 |
| --- | --- |
| `target` | 目标 Git 仓库路径（可指向仓库内任意子目录，默认为当前目录 `.`） |
| `--update` | 升级受管钩子与已存在的 `AGENTS` 托管块，保留现有 `config.json` |
| `--doctor` | 检查本地 `core.hooksPath`、钩子权限/版本、`config.json` 合法性与本机工具链 |
| `--with-agents` | 在目标文档中幂等写入或更新受管规范块（`<!-- git-conventions:start/end -->`） |
| `--agents-file <rel>` | 配合 `--with-agents` / `--update` 指定相对仓库根的目标文档（默认 `AGENTS.md`） |
| `--with-local-example` | 一并复制 `.githooks/pre-commit.local.example` 到目标仓库 |
| `--force` | 强制接管并覆盖未受管的已有钩子（默认备份为 `.bak`） |
| `--no-backup` | 配合 `--force` 使用，覆盖未受管钩子时不生成 `.bak` 备份 |
| `--force-config` | 覆盖目标仓库已有的 `.githooks/config.json`（与 `--update` 同时使用时不生效） |
| `--dry-run` | 仅打印将执行的动作，不修改任何文件或 Git 配置 |
| `--print-agents` | 直接向标准输出打印规范模板原文并退出 |

---

### 场景 6：配合 AI Coding Agent 使用（Skill 与 `AGENTS.md`）

仓库同时提供可直接喂给 AI 编码助手的规范块与标准 Agent Skill：

1. **写入项目级 AI 指令（`AGENTS.md` / `CLAUDE.md`）**：
   - 安装时传 `--with-agents`（或 `--agents-file CLAUDE.md`），脚本会用 `<!-- git-conventions:start/end -->` 托管块写入规范与第 5 节 `AI Agent Guidelines`（明确禁止 `--no-verify`、禁止 AI trailer、要求修复失败根因后重新暂存提交）。
   - 后续执行 `--update` 时会自动同步更新该托管块，不影响文档其余内容。

2. **作为 Agent Skill 安装到编码助手**：

   ```bash
   npx skills add shenghuo2/git-conventions
   ```

   Skill 源文件位于 [`skills/git-conventions/SKILL.md`](skills/git-conventions/SKILL.md)，支持直接对 Agent 下达如下指令：

   ```text
   使用 git-conventions skill 为当前仓库接入本地 Git 规范与强校验钩子，并按项目技术栈调整 .githooks/config.json。
   升级当前仓库的 .githooks 受管脚本并运行 --doctor 检查。
   ```

---

## 安装与前提条件（Install）

### 环境要求

- **Git 2.9+**（支持 `core.hooksPath`）
- **Python 3.10+**（`install.py`、`commit-msg`、`pre-commit` 均仅依赖标准库，无需虚拟环境或 `pip install`）
- **可选工具链**：`gofmt`（Go 格式化校验）、`ruff`（Python lint/format 校验）、`bash` / `sh`（Shell 语法预检）

### 获取本模板仓库

```bash
git clone https://github.com/shenghuo2/git-conventions.git /path/to/git-conventions
```

无需安装或构建步骤，直接运行 `python3 /path/to/git-conventions/scripts/install.py` 即可。

---

## 校验规则与配置参考（Rules & Configuration Reference）

| 阶段 / 钩子 | 默认强制校验项 | 主要配置键（`.githooks/config.json`） |
| --- | --- | --- |
| `commit-msg` | Conventional Commits 中文简述格式、10 种标准 `type`、禁 AI/Co-Authored-By trailer、豁免 `Merge ` / `Revert ` | `commit_msg.*` |
| `pre-commit`（1）路径卫生 | 拦截 `.env*`（放行 `.env.example` / `.env.sample` / `.env.template` / `.env.schema`）、`*_SUMMARY.md`、`*.db`/`*.sqlite*`、`*.pem`/`*.key`、`id_rsa`/`id_ed25519`、`node_modules/`、`.venv/`、`__pycache__/` 等 | `staging.*` |
| `pre-commit`（2）大文件拦截 | 在加载 Blob 前用 `git cat-file -s` 检查体积，默认上限 `5242880` 字节（5 MiB） | `large_files.*` |
| `pre-commit`（3）冲突标记 | 拦截新增行中的合并冲突标记（Markdown 中单独允许 `=======` 分隔线） | `conflict_markers.*` |
| `pre-commit`（4）明文密钥扫描 | 扫描私钥头、AWS/GitHub/Google/Slack/Stripe 等 Token 及硬编码口令，输出脱敏为 `xxxx***` | `secrets.*` |
| `pre-commit`（5）英文注释 | 新增代码行内注释须为英文（支持 Python、Shell、Go、JS/TS、Java/Kotlin、C/C++、Rust 生命周期等） | `english_comments.*` |
| `pre-commit`（6）语言静态检查 | 对暂存 Blob 运行 `python ast.parse`、`ruff`、`gofmt`、`bash -n`/`sh -n`、严格 JSON 检查（默认跳过 `tsconfig*.json`、`.vscode/*.json` 等 JSONC） | `toolchain.*` |
| `pre-commit`（7）项目扩展 | 按路径 glob 触发 `custom_commands` 及可执行 `.githooks/pre-commit.local` | `custom_commands` |

全部默认键值与规范原文请直接查阅：
- 默认配置模板：[`template/.githooks/config.json`](template/.githooks/config.json)
- Agent 规范片段：[`template/AGENTS.git-conventions.md`](template/AGENTS.git-conventions.md)

---

## 边界与注意事项（Caveats）

- **本地钩子并非不可绕过**：任何本地 Git 钩子都可通过 `git commit --no-verify`（`-n`）跳过；若需服务端不可绕过门禁，请配合远端 CI 校验使用。
- **本地配置不随克隆传播**：`git clone` 不会复制 `--local core.hooksPath`，团队协作者首次克隆后仍需执行一次 `git config --local core.hooksPath .githooks`。
- **密钥扫描属启发式规则**：内置正则面向高置信度凭据模式（并自动过滤常见占位符与行内允许标记），不能替代专用密钥管理系统或远端仓库安全扫描。
- **`ruff` 自动模式触发条件**：`toolchain.python.ruff` 默认值为 `"auto"`，仅当目标仓库存在 `.venv/bin/ruff`、`ruff.toml` / `.ruff.toml` 或 `pyproject.toml` 内含 `[tool.ruff` 时才会调用，且永远不会自动执行 `uv sync`。
- **注释语言检查作用域**：仅检查 `git diff --cached` 中新增/修改的注释行，历史存量中文注释不会阻塞无关提交；特定生成文件可通过 `english_comments.ignore_paths` 排除。
- **特殊 Git 对象跳过**：子模块（mode `160000`）、符号链接（mode `120000`）与二进制文件会自动跳过文本 Blob 扫描（路径黑名单与大文件检查仍对普通文件生效）。

---

## 参与贡献（Contributing）

如需修改模板脚本、添加内置校验规则或运行本仓库单元测试，请参阅 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

---

## 许可证（License）

MIT — 详见 [`LICENSE`](LICENSE)。
