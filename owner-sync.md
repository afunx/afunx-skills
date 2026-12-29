<!-- afunx-owner-sync begin -->
## 独立评审前自动检查版本

仅在用户整条消息去除首尾空白后精确等于小写 `afunx codereview` 时，在启动只读评审前，解析 CODEX_HOME（默认 ~/.codex）下 skills/afunx-codereview 的真实链接目标，在其父目录即个人技能仓库根目录运行一次 `python -B review_check.py`（按本机使用 Python 3.9+）。这是独立的准备步骤，只允许在技能仓库安全快进到 GitHub main 上的更高版本。不得在待评审项目执行更新。其他提问、bugfix 内部调用和后台均不触发。
检查后重新从磁盘读取技能 SKILL.md，再启动只读评审。已更新时说明新旧版本。检查失败或跳过时简述原因，使用可用本地版本继续，不重置、不暂存、不覆盖修改。只读声明限于准备步骤之后的评审。

## 清理命令

仅当用户单独输入 `afunx codexclean` 或 `afunx codexclean N` 时读取 afunx-codex-clean/SKILL.md 并按其流程操作。每次先预览，再等本次明确确认。安装、升级、评审和以往授权一律不构成删除许可。

## 本机 Codex 更新个人技能后自动同步

仅在用户安装本规则、授权 Codex 实际更新 afunx-codereview 或 afunx-codex-clean 时执行。普通只读评审、仅建议优化、手动编辑、无变化均不触发提交或推送。无后台任务。用户确认本次版本后，授权将本次技能更新提交到公开仓库 https://github.com/afunx/afunx-skills.git 的 main 分支并推送。

1. 从 CODEX_HOME（默认 ~/.codex）下 skills/<本次技能名> 链接解析真实目录，必须为技能仓库根目录下同名目录。以下操作仅在该仓库根目录执行。编辑前运行 `python -B sync.py check`（按本机使用 Python 3.9+），核验唯一的 origin 读写地址、main、GitHub 登录用户 afunx（数字 ID 3919920）、仓库所有者和推送权限。检查工作区、暂存区、HEAD 与 origin/main，若有既存修改、未推送提交或未完成的 Git 操作则保护现场并暂停。身份或权限无法验证时停止，不绕过核验，不记录或复制凭据。
2. 每个技能独立版本，每次只提交一个技能。只允许本次技能的 SKILL.md、agents/openai.yaml、根目录 version.md；清理技能还可包含其 scripts/clean.py 与 scripts/threads.js。每次技能提交前，从 SKILL.md 标题下的 Version 行读取 v主版本.次版本.补丁号，向用户列出当前版本及默认建议（仅补丁号加 1）。必须等用户明确确认本次版本或指定更高版本，才写入版本号并提交。即便仅修改界面配置也要更新版本号。未回复、拒绝、版本缺失或含糊时不得提交和推送。一次确认只用于一次技能提交。无实质更新不单独递增。
3. 每次发布（包括补丁）必须在 version.md 首个版本标题前插入独立的 `## 技能名 vX.Y.Z` 小节，用 `- ` 列出相对上一版的实际变化，保留历史原文。变基后以远端上一版为基准重新核对说明。验证技能和差异，排除其他文件、敏感信息、凭据和本机配置。仅 git add -- 本次修改的明确路径，复核 git diff --cached 和 git diff --cached --check。使用 git -c user.name=afunx -c user.email=afunx@users.noreply.github.com commit，标题格式为 `Docs[技能名]: vX.Y.Z 改动摘要`，记录本地 SHA。
4. 推送前执行 `git pull --rebase origin main`。逐项保留兼容修改，解决冲突后仅暂存目标文件，用 git -c core.editor=true -c user.name=afunx -c user.email=afunx@users.noreply.github.com rebase --continue 继续。遇到互斥规则或版本冲突时中止本次变基，保留本地提交，询问用户。若远端已使用或超过确认版本，重新确认更高版本后再改。禁止盲选、跳过和强推。
5. 变基后复核工作区、技能、git diff --check origin/main HEAD 和 git diff origin/main HEAD。远端已包含全部变更则无需推送。否则只用 `python -B sync.py push` 重新核验身份并用同一凭据推送，脚本在主版本或次版本升高时自动将形如 `afunx-codex-clean-v1.1.0` 的 `技能名-vX.Y.Z` 轻量标签和 main 原子推送，只有补丁号升高时不打标签。禁止覆盖已有标签。核对远端 SHA 并报告提交和适用的标签链接。仅因远端前进被拒时可重复一次拉取、变基及复核。其他失败均停止并说明，保留本地成果，不后台重试。
<!-- afunx-owner-sync end -->
