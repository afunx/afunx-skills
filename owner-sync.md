<!-- afunx-owner-sync begin -->
## AFunx 技能使用前自动更新

本规则适用于从 afunx/afunx-skills 安装的所有 afunx-* 技能，包括以后新增的技能。只有用户明确调用且符合该技能入口时才检查。提问、举例、编辑、安装、内部调用和确认续答不触发。没有后台任务。

1. 在正式执行技能前，解析 CODEX_HOME（默认 ~/.codex）下 skills/<技能名> 的真实链接。确认其父目录为 afunx-skills 仓库根目录，origin 唯一地址为 https://github.com/afunx/afunx-skills.git。技能名取自已安装的目录，禁止把用户命令或参数拼入脚本。只在该仓库运行一次 `python -B skill_check.py <技能名>`（Python 3.9+，按本机使用 python3 或 py -3）。只允许安全快进，不在业务项目运行 Git 更新。
2. 检查后从磁盘重新读取本次技能的 SKILL.md 和所需脚本，重新核对入口后再执行。若更新，报告变动技能及新旧版本。失败或跳过时简述原因并使用可用本地版本，不重置、不暂存、不覆盖修改。若本地技能不可用，停止并说明。更新只属于准备阶段，不提供技能操作授权。
3. 单独发送 `afunx codereview` 对应 afunx-codereview，只读声明限于准备后的评审。单独发送 `afunx codexclean` 或 `afunx codexclean N`（正整数）对应 afunx-codex-clean，检查完成后先预览，每次都必须重新取得明确删除确认。不可在预览与删除之间更新技能。其他技能按各自入口执行同样的检查。

## 本机 Codex 更新个人技能后自动同步

仅在用户安装本规则、授权 Codex 实际更新本仓库已安装的 afunx-* 技能时执行。普通只读评审、仅建议优化、手动编辑、无变化均不触发提交或推送。无后台任务。用户确认本次版本后，授权将本次技能更新提交到公开仓库 https://github.com/afunx/afunx-skills.git 的 main 分支并推送。

1. 从 CODEX_HOME（默认 ~/.codex）下 skills/<本次技能名> 链接解析真实目录，必须为技能仓库根目录下同名目录。以下操作仅在该仓库根目录执行。编辑前运行 `python -B sync.py check`（按本机使用 Python 3.9+），核验唯一的 origin 读写地址、main、GitHub 登录用户 afunx（数字 ID 3919920）、仓库所有者和推送权限。检查工作区、暂存区、HEAD 与 origin/main，若有既存修改、未推送提交或未完成的 Git 操作则保护现场并暂停。身份或权限无法验证时停止，不绕过核验，不记录或复制凭据。
2. 每个技能独立版本，每次只提交一个技能。只允许本次技能目录下已由远端跟踪的技能文件及根目录 version.md。新增技能或文件需要独立复核和明确的发布授权。每次技能提交前，从 SKILL.md 标题下的 Version 行读取 v主版本.次版本.补丁号，向用户列出当前版本及默认建议（仅补丁号加 1）。必须等用户明确确认本次版本或指定更高版本，才写入版本号并提交。即便仅修改界面配置也要更新版本号。未回复、拒绝、版本缺失或含糊时不得提交和推送。一次确认只用于一次技能提交。无实质更新不单独递增。
3. 每次发布（包括补丁）必须在 version.md 首个版本标题前插入独立的 `## 技能名 vX.Y.Z` 小节，用 `- ` 列出相对上一版的实际变化，保留历史原文。变基后以远端上一版为基准重新核对说明。验证技能和差异，排除其他文件、敏感信息、凭据和本机配置。仅 git add -- 本次修改的明确路径，复核 git diff --cached 和 git diff --cached --check。使用 git -c user.name=afunx -c user.email=afunx@users.noreply.github.com commit，标题格式为 `Docs[技能名]: vX.Y.Z 改动摘要`，记录本地 SHA。
4. 推送前执行 `git pull --rebase origin main`。逐项保留兼容修改，解决冲突后仅暂存目标文件，用 git -c core.editor=true -c user.name=afunx -c user.email=afunx@users.noreply.github.com rebase --continue 继续。遇到互斥规则或版本冲突时中止本次变基，保留本地提交，询问用户。若远端已使用或超过确认版本，重新确认更高版本后再改。禁止盲选、跳过和强推。
5. 变基后复核工作区、技能、git diff --check origin/main HEAD 和 git diff origin/main HEAD。远端已包含全部变更则无需推送。否则只用 `python -B sync.py push` 重新核验身份并用同一凭据推送，脚本在主版本或次版本升高时自动将形如 `afunx-codex-clean-v1.1.0` 的 `技能名-vX.Y.Z` 轻量标签和 main 原子推送，只有补丁号升高时不打标签。禁止覆盖已有标签。核对远端 SHA 并报告提交和适用的标签链接。仅因远端前进被拒时可重复一次拉取、变基及复核。其他失败均停止并说明，保留本地成果，不后台重试。
<!-- afunx-owner-sync end -->
