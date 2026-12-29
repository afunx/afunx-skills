# AFunx Skills

**[查看各版本更新内容](version.md)** · [Git 标签](https://github.com/afunx/afunx-skills/tags)

[afunx-codereview](afunx-codereview/SKILL.md) 评审 Git 暂存区并生成提交信息建议。仓库公开，任何人都可以下载。自动同步仅供 GitHub 账号 `afunx` 使用。

## [afunx-codex-clean](afunx-codex-clean/SKILL.md)

| 单独发送 | 预览范围 |
| --- | --- |
| `afunx codexclean` | 30 天以前 |
| `afunx codexclean 7` | 7 天以前，可换成其他正整数 |

按最后更新时间和文件修改时间判断，过期的普通、归档会话仍按原规则处理。**每次先按盘符和目录预览数量与大小，单独确认后才永久删除。** 取消或不回复均不清理。确认只限本次预览，15 分钟后失效。安装和升级不会触发清理。

文件清理只检查以下四类位置。

| 目录 | 清理范围 |
| --- | --- |
| `.codex/cache` | 过期的普通缓存文件 |
| `.codex/tmp`、`.codex/.tmp` | 过期的临时文件、截图、视频、日志及常见分析中间文件，按 [清理脚本](afunx-codex-clean/scripts/clean.py) 中的扩展名清单筛选 |
| 独立的 `.codextemp` | 仅各本地固定盘根目录和当前用户对应目录下的同名文件夹，使用相同临时文件扩展名清单，不搜索项目目录 |

Windows 检查用户主目录、CODEX_HOME、各本地固定盘根目录及当前用户对应位置的 `.codex`。其他位置可在 `AFUNX_CODEX_HOMES` 中列出完整目录，以分号分隔。其中 `.codex` 需要同时有 Codex 配置或安装标记、以及会话或技能标记。独立的 `.codextemp` 无需相邻的 `.codex`，请只存放可丢弃的临时文件。不会全盘搜索或扫描其他用户的个人目录。

- 只删除能取得独占句柄、身份与预览一致的普通文件。跳过链接、重解析点、多重硬链接、锁、运行时启动器和插件目录。不递归删除目录，不清理系统临时目录、附件或其他程序的缓存。
- 无法核验占用时保留文件。文件清理使用 Windows 独占句柄，其他平台暂仅支持会话清理。
- 会话范围限当前实例可列出的跨项目会话。保留当前、置顶和运行中的会话。无法通过 Codex 桌面端 list_threads、当前线程标识和 CLI 核实会话时仅预览可核验的文件。不直接修改会话数据库。

### 会话清理失败时

预览会区分可删除、受阻和无法核实的会话。Windows 下会在预览和执行前检查 Codex 状态库及相关文件的共享访问。会话受阻时只可确认清理已预览的文件，不会在锁解除后自动补删会话。

| 提示 | 处理方式 |
| --- | --- |
| Windows 32 / 33 | 文件共享或锁冲突。保存工作，正常退出其他使用同一数据目录的 Codex 实例，必要时重启 Codex 后重新预览。不要手动删除数据库、WAL 或共享内存文件。 |
| Windows 5 | 当前进程无访问权限，检查当前用户及 Codex 数据目录权限。 |
| CLI 不支持、启动失败或超时 | 核对本机 Codex CLI 和桌面端。超时后先检查会话是否还在，再决定是否重新预览。 |
| 删除后仍可见或列表不可用 | 删除结果尚未核实，刷新普通和归档列表后检查。 |

执行中出错会停止，报告阶段、会话序号、已确认的进度和可用错误码。只展示经过筛选的诊断，不输出原始命令日志。每次重试都要重新预览并确认。

## 在新电脑安装并启用同步

可以直接把下面这段话发给新电脑上的 Codex。

> 请按 https://github.com/afunx/afunx-skills 的 README 安装或升级仓库中的全部技能，启用每次使用前自动检查和拉取更新、版本确认和同步。优先复用已有 Git 仓库。如果只有 ZIP 或还没下载，请用 Git 克隆。保留已有个人指令，安装后检查技能链接和账号权限。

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
- 在 `CODEX_HOME`（默认 `~/.codex`）下为每个符合约定的技能创建独立目录链接，并将规则追加到全局 `AGENTS.md`。保留已有内容，同一版本可重复安装。请保留仓库目录。
- 看到 `Installed` 后新开 Codex 会话。在任意 Git 项目暂存改动，单独发送 `afunx codereview`。评审只读，优先使用项目中的 bmad-code-review，缺失时直接评审。

## 从旧版安装升级

旧版需要手动升级一次。在技能仓库根目录确认 `git status --short` 无输出，执行以下命令，再新开 Codex 会话。macOS / Linux 使用 `python3`。

```sh
git pull --ff-only origin main
python -B sync.py install
```

安装器可替换已知旧版安装器生成的原始规则块，保留块外的个人指令。若已自行修改规则，请先对比 [最新规则](owner-sync.md) 并合并。若另有独立的旧版评审前检查指令，合并时只保留一份。

## 所有技能在使用前检查更新

独立调用已安装的技能时，Codex 先在个人技能仓库运行 [skill_check.py](skill_check.py)。例如 `afunx codereview` 和 `afunx codexclean 7` 都会先检查 GitHub main，再从磁盘读取技能。本次调用就能使用新版本。清理仍然先预览、再单独确认。提问、确认续答和后台都不会触发检查。

所有技能共用一个 Git 工作区。只要有技能发布新版，就会逐个核对变动技能的版本并一起快进，包括没有标签的补丁。只更新清理技能时，评审技能的版本号保持不变。检查不提交、不推送，也不改动当前业务项目。

- 断网、本地有修改、分支分叉或版本异常时，保留本地版本并提示原因。
- 涉及安装器、公共脚本、全局规则或删除文件的变更，按上方升级步骤处理。单纯更新已有技能无需重装。
- 可在技能仓库手动运行 `python -B skill_check.py afunx-codex-clean` 检查并拉取。该命令不会启动清理。

### 新增技能如何接入

在仓库根目录新增 `afunx-<名称>/SKILL.md`，目录名使用小写英文字母、数字和单连字符。文件头的 `name: afunx-<名称>` 必须与目录一致，在正文单独写一行 `Version: v1.0.0`，并在技能内说明触发方式。使用普通文件，提交时包含所需脚本和资源。

各电脑取得新目录后，在仓库运行一次 `python -B sync.py install`，新开 Codex 会话即可。安装器自动发现 Git 已跟踪的技能，后续使用前自动检查，无需再修改脚本或维护技能名单。仅复制目录而未安装全局规则的技能不启用此能力。

## 版本确认和发布

Codex 实际更新技能后，会先询问版本号。例如当前为 `v1.0.0`，默认建议 `v1.0.1`。确认后才更新 SKILL.md 的 Version 行并提交。随后执行 `git pull --rebase origin main`、复核差异、重新核验账号、推送并核对远端提交。冲突无法安全处理或版本被占用时暂停确认。

每次技能更新都在 [version.md](version.md) 顶部的第一个版本前新增 `## 技能名 vX.Y.Z`，分点说明相对上一版的变化，保留旧记录。每个技能独立版本，单次发布限一个技能及其版本记录。自动发布只包含该技能在远端已有的文件及版本记录。脚本检查版本递增、变更记录和单个提交的文件范围。

以下以评审技能为例，清理技能使用自己的前缀 `afunx-codex-clean-`。

| 版本变化 | Git 标签 |
| --- | --- |
| 首次发布 v1.0.0 | afunx-codereview-v1.0.0 |
| v1.0.0 → v1.0.1 | 不创建 |
| v1.0.1 → v1.1.0 | afunx-codereview-v1.1.0 |
| v1.1.0 → v2.0.0 | afunx-codereview-v2.0.0 |

主版本或次版本升高时，`sync.py push` 会把 main 和 `技能名-vX.Y.Z` 轻量标签一起原子推送，核验两者指向同一提交。遇到同名标签会停止，不覆盖。只增加补丁号时仅推送 main。

## 常见问题

- **检查账号**。在仓库运行 `python -B sync.py check`。只验证身份和模拟推送，不修改配置。账号不符时检查 Git 凭据管理器，提交作者姓名和邮箱不能证明登录身份。
- **已有技能或规则冲突**。先对比并备份同名技能到 skills 外。已有其他版本同步规则或 AGENTS.override.md 时，手动合并并保留其他指令，再运行安装。不要删除未同步的修改。
- **只使用评审**。无需安装同步规则。将仓库中的 afunx-codereview 目录复制到 Codex 的 skills 目录，避免覆盖已有文件。
- **权限边界**。脚本仅约束这套同步流程。仓库写权限由 GitHub 管理，若只允许自己写入，请勿向其他协作者、应用或部署密钥授予写权限。
