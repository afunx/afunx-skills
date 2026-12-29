# AFunx Skills

个人 Codex 技能集。当前收录 [afunx-codereview](afunx-codereview/SKILL.md)。

## 在另一台 Windows 电脑安装

在 PowerShell 中运行以下命令。需要 Git 和可用的 Codex 环境。仓库默认放在用户主目录下的 code 文件夹，可自行修改 `$repo`。如果已克隆此仓库，直接将 `$repo` 指向已有目录并跳过克隆。

```powershell
$repo = Join-Path $HOME 'code\afunx-skills'
$skills = Join-Path $HOME '.codex\skills'
$link = Join-Path $skills 'afunx-codereview'
if (Test-Path -LiteralPath $link) { throw '已存在同名技能，请先对比并备份到 skills 目录之外。' }
git clone https://github.com/afunx/afunx-skills.git $repo
if ($LASTEXITCODE -ne 0) { throw '克隆失败，请检查网络和目标路径。' }
New-Item -ItemType Directory -Force -Path $skills | Out-Null
New-Item -ItemType Junction -Path $link -Target (Join-Path $repo 'afunx-codereview')
Get-Item -LiteralPath $link | Select-Object LinkType, Target
```

确认 LinkType 为 Junction，且 Target 指向仓库中的技能目录。保留本地仓库，移动仓库后需重建链接。自定义了 CODEX_HOME 时，请相应调整技能目录。

## 使用

在目标 Git 项目中暂存需要评审的变更，打开新的 Codex 会话，单独发送小写指令 `afunx codereview`。技能只评审暂存区并给出提交信息建议。项目提供 bmad-code-review 时会调用它，否则直接评审。独立使用不依赖 afunx-bugfix。

## 同步更新

目录链接让 Codex 和本机仓库共用文件。跨电脑同步仍需 Git。在仓库根目录执行以下操作。

1. 修改前运行 `git status --short`，工作区干净时执行 `git pull --ff-only`。
2. 在一台电脑上修改技能后，检查差异并推送。公开仓库请先检查提交身份及文件内容，避免上传隐私信息。

```powershell
git add -- afunx-codereview/SKILL.md afunx-codereview/agents/openai.yaml
git diff --cached --check
git diff --cached
# 确认内容后按实际改动填写提交说明
git commit -m "Docs[afunx-codereview]: 更新评审规则"
git push
```

3. 在另一台电脑的仓库中执行 `git pull --ff-only`，再打开新的 Codex 会话。若本地有未提交的改动或分支已分叉，先对比并保留双方修改，避免强制覆盖。
