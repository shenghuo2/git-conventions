# git-conventions

一套可复用的仓库级 Git 提交规范与本地强校验工具集（Python 3.10+ 零第三方依赖），用于一键部署到任意项目并保持项目间一致、可定制、不可误绕过的提交门禁。

## 包含内容

```text
git-conventions/
├── template/
│   ├── AGENTS.git-conventions.md          # 可嵌入 AGENTS.md / CONTRIBUTING.md 的规范模板
│   └── .githooks/
│       ├── commit-msg                     # 提交信息强校验钩子
│       ├── pre-commit                     # 暂存区卫生、防泄密、注释语言与语法/格式校验钩子
│       ├── config.json                    # 声明式项目配置（白名单、忽略路径、体积阈值等）
│       └── pre-commit.local.example       # 项目自定义扩展钩子示例
├── scripts/
│   └── install.py                         # 安装 / 升级 / 体检 CLI（仅操作 --local git config）
└── tests/                                 # 覆盖所有校验规则与 CLI 行为的单元测试
```

## 快速接入到目标项目

所有操作均**仅写入目标仓库的 `--local` Git 配置**（`git config --local core.hooksPath .githooks`），不会修改本机全局配置。

```bash
# 1. 安装 hooks + 默认 config.json，并启用本地 core.hooksPath
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo

# 2. 同时将规范段落幂等写入目标仓库的 AGENTS.md（使用起止标记包裹，后续可自动升级）
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo --with-agents

# 3. 如需项目自定义 pre-commit.local 模板
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo --with-local-example
```

新克隆目标仓库的开发者只需在项目根目录执行一次：

```bash
git config --local core.hooksPath .githooks
```

### 升级与体检

```bash
# 仅升级受管 hook 脚本与已存在的 AGENTS 托管块（保留现有 config.json 与 pre-commit.local）
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo --update

# 检查目标仓库 hooks 状态、可执行权限、版本一致性与可用工具链
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo --doctor

# 若目标仓库已有未受管 hook，强制接管（默认会保留 .bak 备份）
python3 /Users/shenghuo2/code/git-conventions/scripts/install.py /path/to/your-repo --force
```

## 强校验规则矩阵

| 钩子 | 默认强制校验项 | 可配置项（`.githooks/config.json`） |
| --- | --- | --- |
| `commit-msg` | 格式 `<type>(<scope>): <中文简述>`；10 种标准 `type`；主题含中文；禁止 `Co-Authored-By:` / `Generated-By:` / `AI-Assisted-By:`；豁免 `Merge ` / `Revert ` | `allowed_types`, `allowed_scopes`, `max_subject_length`, `require_chinese_subject`, `require_chinese_body`, `forbidden_trailers` |
| `pre-commit` | 禁止敏感/临时/产物文件（`.env*`、`.db`、`.pem`、`.key`、`*_SUMMARY.md`、`node_modules/`、`.venv/` 等） | `staging.extra_forbidden_*`, `staging.allow_paths`, `staging.allow_env_basenames` |
| `pre-commit` | 单文件体积上限（默认 5 MiB，基于 `git cat-file -s` 预检） | `large_files.enabled`, `large_files.max_file_bytes`, `large_files.allow_paths` |
| `pre-commit` | 合并冲突标记拦截（`<<<<<<<` / `=======` / `>>>>>>>`） | `conflict_markers.enabled`, `conflict_markers.ignore_paths` |
| `pre-commit` | 新增行明文密钥/Token 扫描（私钥头、AWS/GitHub/Google/Slack/Stripe 等及硬编码口令），输出自动脱敏 | `secrets.enabled`, `secrets.ignore_paths`, `secrets.allow_regexes`, `secrets.extra_patterns` |
| `pre-commit` | 新增行内代码注释必须为英文（支持 Python、Shell、Go、JS/TS、Java/Kotlin、C/C++、Rust 生命周期等） | `english_comments.enabled`, `english_comments.extensions`, `english_comments.ignore_paths` |
| `pre-commit` | 针对暂存区 Blob 的语法与格式检查：`python ast.parse`、`ruff`（auto/always/off）、`gofmt`、`bash -n`/`sh -n`、`json`（默认跳过 JSONC 如 `tsconfig*.json`） | `toolchain.python`, `toolchain.go`, `toolchain.shell`, `toolchain.json` |
| `pre-commit` | 项目级扩展命令与 `.githooks/pre-commit.local` | `custom_commands`, `.githooks/pre-commit.local` |

## 项目扩展方式

1. **调整内置规则**：编辑目标仓库中的 `.githooks/config.json`（优先使用 `extra_forbidden_*`、`allow_paths`、`ignore_paths` 等增量字段）。
2. **临时绕过误报的伪密钥行**：在该行注释中加入 `githooks:allow-secret`（或在 `secrets.allow_regexes` 中配置正则）。
3. **添加项目专属静态检查**：将 `.githooks/pre-commit.local.example` 重命名为 `.githooks/pre-commit.local` 并赋予可执行权限，或在 `config.json` 的 `custom_commands` 中配置：

```json
{
  "custom_commands": [
    {
      "name": "go vet",
      "match_globs": ["**/*.go", "*.go"],
      "command": ["go", "vet", "./..."]
    }
  ]
}
```

## 运行本仓库测试

```bash
python3 -m unittest discover -s tests -v
```
