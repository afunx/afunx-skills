# AFunx Skills

[afunx-codereview](afunx-codereview/SKILL.md) 评审 Git 暂存区并生成提交信息建议。仓库公开，任何人都可以下载。自动同步仅供 GitHub 账号 `afunx` 使用。

## 在新电脑安装并启用同步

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

## 如何同步

Codex 实际更新技能后，会先询问版本号。例如当前为 `v1.0.0`，默认建议 `v1.0.1`。确认后才更新 SKILL.md 的 Version 行并提交。随后执行 `git pull --rebase origin main`、复核差异、重新核验账号、推送并核对远端提交。冲突无法安全处理或版本被占用时暂停确认。

日常自动发布仅允许 SKILL.md 和 agents/openai.yaml。脚本会检查单个提交、文件范围和版本递增。版本确认由 Codex 在提交前执行。普通评审和手动保存不会触发同步，没有后台监听。

**另一台电脑获取更新**时，进入仓库确认工作区干净，运行 `git pull --ff-only origin main` 后新开 Codex 会话。仅技能更新无需重装。全局规则如有变化，请对照 owner-sync.md 合并已有规则。

## 常见问题

- **检查账号**。在仓库运行 `python -B sync.py check`。只验证身份和模拟推送，不修改配置。账号不符时检查 Git 凭据管理器，提交作者姓名和邮箱不能证明登录身份。
- **已有技能或规则冲突**。先对比并备份同名技能到 skills 外。已有其他版本同步规则或 AGENTS.override.md 时，手动合并并保留其他指令，再运行安装。不要删除未同步的修改。
- **只使用评审**。无需安装同步规则。将仓库中的 afunx-codereview 目录复制到 Codex 的 skills 目录，避免覆盖已有文件。
- **权限边界**。脚本仅约束这套同步流程。仓库写权限由 GitHub 管理，若只允许自己写入，请勿向其他协作者、应用或部署密钥授予写权限。
