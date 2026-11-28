# 参与贡献（Contributing）

本文档面向 `git-conventions` 仓库的维护者与贡献者。工具接入与日常使用方法请参阅 [`README.md`](README.md)。

## 仓库结构

```text
git-conventions/
├── LICENSE                                # MIT 开源许可证
├── template/
│   ├── AGENTS.git-conventions.md          # 可嵌入目标仓库 AGENTS.md / CLAUDE.md 的规范模板
│   └── .githooks/
│       ├── commit-msg                     # 提交信息强校验钩子
│       ├── pre-commit                     # 暂存区卫生、防泄密、注释语言与语法/格式校验钩子
│       ├── config.json                    # 声明式默认配置
│       └── pre-commit.local.example       # 项目自定义扩展钩子示例
├── skills/
│   └── git-conventions/
│       └── SKILL.md                       # 面向 AI Coding Agent 的标准 Skill 指令
├── scripts/
│   └── install.py                         # 安装 / 升级 / 体检 CLI
└── tests/
    ├── test_commit_msg.py                 # commit-msg 单元测试
    ├── test_pre_commit.py                 # pre-commit 单元测试
    └── test_install.py                    # install.py CLI 单元测试
```

## 本仓库自举开发设置

本仓库使用自身的模板钩子进行自举校验。克隆后请在仓库根目录启用本地钩子路径：

```bash
git config --local core.hooksPath template/.githooks
```

日常开发约束请遵守 [`AGENTS.md`](AGENTS.md) 中的规范（包括中文提交信息、代码注释使用英文、不提交 `*_SUMMARY.md` 或本地凭据）。

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## 修改受管钩子时的注意事项

- `template/.githooks/commit-msg` 与 `template/.githooks/pre-commit` 文件头均包含 `# git-conventions-managed: version=X.Y.Z` 标记，供 `scripts/install.py` 判断受管状态并在 `--doctor` 时比对版本；调整钩子行为时请同步评估版本号与单元测试。
- 修改 `template/AGENTS.git-conventions.md` 后，请同步更新 `AGENTS.md` 中的 `<!-- git-conventions:start/end -->` 托管块保持一致。
- 在编写测试数据（如模拟密钥或冲突标记）时，请通过字符串拼接构造测试样本，避免测试文件自身触发 `pre-commit` 的正则拦截。
