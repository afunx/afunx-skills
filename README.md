# AFunx Skills

**[查看各版本更新内容](version.md)** · [Git 标签](https://github.com/afunx/afunx-skills/tags)

[afunx-codereview](afunx-codereview/SKILL.md) 评审 Git 暂存区并生成提交信息建议。仓库公开，任何人都可以下载。自动同步仅供 GitHub 账号 `afunx` 使用。

## 在新电脑安装并启用同步

可以直接把下面这段话发给新电脑上的 Codex。

> 请按 https://github.com/afunx/afunx-skills 的 README 安装 afunx-codereview，启用评审前自动检查、版本确认和同步。优先复用已有 Git 仓库。如果只有 ZIP 或还没下载，请用 Git 克隆。保留已有个人指令，安装后检查技能链接和账号权限。

每台电脑安装一次。准备 Git 2.31+、Python 3.9+ 和 Codex。使用 Git Credential Manager 在本机登录仓库所有者账号。无需复制其他电脑的凭据。

### Windows PowerShell

```powershell
git credential-manager github login --browser
git clone https://github.com/afunx/afunx-skills.git "$HOME/afunx-skills"
Set-Location "$HOME/afunx-skills"
python -B sync.py install
```

已登录可跳过第一行。若使用 Python 启动器，将 `python` 换成 `py -3`。已克隆仓库时直接进入原仓库，确认工作区干净后运行 `git pull --ff-only origin main`，再执行安装命令。

### macOS / Linux

先配置可供 Git 非交互使用的 GitHub HTTPS 凭据。使用 Git Credential Manager 时可以用上面的浏览器登录命令。

```sh
git clone https://github.com/afunx/afunx-skills.git "$HOME/afunx-skills"
cd "$HOME/afunx-skills"
python3 -B sync.py install
```

### 安装结果

安装前可查看 [安装与核验脚本](sync.py) 和 [全局规则](owner-sync.md)。运行 install 表示同意 Codex 在你确认每次技能版本后将该次技能更新推送至公开仓库。

- 先核对 GitHub 登录名、数字 ID、仓库归属和写权限，模拟推送通过后才安装。脚本不保存令牌。
- 在 `CODEX_HOME`（默认 `~/.codex`）下创建 `skills/afunx-codereview` 目录链接，并将规则追加到全局 `AGENTS.md`。保留已有内容，同一版本可重复安装。请保留仓库目录。
- 看到 `Installed` 后新开 Codex 会话。在任意 Git 项目暂存改动，单独发送 `afunx codereview`。评审只读，优先使用项目中的 bmad-code-review，缺失时直接评审。

## 从旧版安装升级

旧版需要手动升级一次。在技能仓库根目录确认 `git status --short` 无输出，执行以下命令，再新开 Codex 会话。macOS / Linux 使用 `python3`。

```sh
git pull --ff-only origin main
python -B sync.py install
```

安装器可替换首版安装器生成的原始规则块，保留块外的个人指令。若已自行修改规则，请先对比 [最新规则](owner-sync.md) 并合并。若另有独立的旧版评审前检查指令，合并时只保留一份。

## 评审前自动获取新版本

单独发送 `afunx codereview` 时，Codex 先在技能仓库运行 [review_check.py](review_check.py)。它比较 GitHub main 和本地 SKILL.md 的版本号，包含没有标签的补丁版。新版只涉及技能文件和 version.md，且可安全快进时，自动更新并重新读取技能，本次评审即可使用。无需后台监听。

断网、本地有修改、分支分叉或更新涉及其他文件时，会提示并沿用可用的本地版本。涉及安装工具或全局规则的更新，按上方升级步骤处理。评审前检查不会改动待评审项目，也不会提交或推送。

## 版本确认和发布

Codex 实际更新技能后，会先询问版本号。例如当前为 `v1.0.0`，默认建议 `v1.0.1`。确认后才更新 SKILL.md 的 Version 行并提交。随后执行 `git pull --rebase origin main`、复核差异、重新核验账号、推送并核对远端提交。冲突无法安全处理或版本被占用时暂停确认。

每次技能更新都在 [version.md](version.md) 顶部的第一个版本前新增 `## vX.Y.Z`，分点说明相对上一版的变化，保留旧记录。日常同步仅允许技能目录的 SKILL.md、agents/openai.yaml 和根目录 version.md。脚本检查版本递增、变更记录和单个提交的文件范围。

| 版本变化 | Git 标签 |
| --- | --- |
| 首次发布 v1.0.0 | v1.0.0 |
| v1.0.0 → v1.0.1 | 不创建 |
| v1.0.1 → v1.1.0 | v1.1.0 |
| v1.1.0 → v2.0.0 | v2.0.0 |

主版本或次版本升高时，`sync.py push` 会把 main 和同名轻量标签一起原子推送，核验两者指向同一提交。遇到同名标签会停止，不覆盖。只增加补丁号时仅推送 main。

## 常见问题

- **检查账号**。在仓库运行 `python -B sync.py check`。只验证身份和模拟推送，不修改配置。账号不符时检查 Git 凭据管理器，提交作者姓名和邮箱不能证明登录身份。
- **已有技能或规则冲突**。先对比并备份同名技能到 skills 外。已有其他版本同步规则或 AGENTS.override.md 时，手动合并并保留其他指令，再运行安装。不要删除未同步的修改。
- **只使用评审**。无需安装同步规则。将仓库中的 afunx-codereview 目录复制到 Codex 的 skills 目录，避免覆盖已有文件。
- **权限边界**。脚本仅约束这套同步流程。仓库写权限由 GitHub 管理，若只允许自己写入，请勿向其他协作者、应用或部署密钥授予写权限。
