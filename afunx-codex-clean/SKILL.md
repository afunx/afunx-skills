---
name: afunx-codex-clean
description: "Run only for the standalone command afunx codexclean or afunx codexclean N. Preview local Codex cache, temporary files and inactive ordinary and archived sessions older than N days (default 30). Require fresh explicit user confirmation before every cleanup."
---

# AFunx Codex Clean

Version: v1.0.4

## 触发与范围

仅当用户整条消息去除首尾空白后匹配 `^afunx codexclean(?: +([1-9][0-9]*))?$` 才启动。没有参数取 30，`afunx codexclean 7` 取 7。只接受正整数天数，非法参数说明用法并停止，不回退到默认值。说明、引用、修改本技能、定时任务和其他技能的调用均不触发。

- 范围为本机当前 Codex 可列出的所有项目的普通和归档交互会话，以及下述范围内的缓存和临时文件。按预览时刻向前 N × 24 小时，严格早于截止时间才入选。会话取创建和最后更新中较晚的时间，文件取最后修改时间。
- Windows 文件范围仅限已核验的个人 .codex 下 cache、tmp、.tmp，各固定盘根目录或当前用户对应目录下的独立 .codextemp，以及当前用户主目录下的 AppData/Local/Temp。其他 .codex 根路径可由 AFUNX_CODEX_HOMES 指定。只由脚本按清单筛选，严禁临时扩大范围、删除目录或扫描 Windows/Temp 等系统临时目录。保留插件、锁、链接、占用中及不能独占复核的文件。其他系统文件清理不可用时明确告知。
- AppData/Local/Temp 包括根目录文件及子目录中的文件，不跟随 TEMP、TMP 环境变量重定向。预览时单列该组数量和大小，明确提醒其中可能包含其他应用的临时文件，确认问题中点明该组（如有入选文件）。
- 在上述 tmp、.tmp、.codextemp 和 AppData/Local/Temp 临时目录中，白名单包含 Android 构建、图像和性能分析文件（.apk、.so、.rgba、.pftrace、.dex、.aab、.apks、.aar），扩展名不区分大小写。仍须通过时间和保护检查，预览后单独确认才可删除。
- 保护当前、置顶、运行中及状态不明的会话。不可确认当前线程、置顶列表、分页或 CLI 删除能力时，不删除会话。会话列表缺少的记录不能推测补齐。文件跳过链接、重解析点和多重硬链接。
- 不碰账号、配置、项目、其他目录、SQLite 或会话文件。不得手动删 JSONL、改数据库或将归档冒充删除。只通过 Codex 官方 CLI 删除已核准 UUID。不要打印会话内容、标题、ID、路径明细或凭据。

## 每次执行都要单独确认

1. 先只读预览。使用下面的执行方式运行 `preview`。告知天数、截止时间与时区、普通及归档会话数、按盘符和目录分组的文件数量与大小（groups）、因占用或身份核验跳过的候选数（protected），说明会话永久删除不可恢复。会话不可用时明确标记并解释 sessionIssue。blockedOrdinary、blockedArchived 为受阻的过期候选数，不在确认范围内。未知数量不能写成 0。若仅文件可清理，只请求文件确认，恢复后也不能补删会话。无可清理项目时结束。
2. 必须在本次预览之后单独询问用户“确认永久删除上述范围内的会话和文件吗？”，仅询问预览中实际入选的类别。优先使用交互确认工具，默认选取消。保持当前任务等待答复。原始命令、之前的同意、笼统授权或命令内写的确认都不算。拒绝、含糊、超时或更换天数时执行 `cancel` 并停止。没有明确确认绝对不能执行删除。
3. 仅在本次明确确认后，用相同天数运行一次 `confirmed`。计划仅保存在当前工具会话内，15 分钟过期，执行即失效。计划丢失、范围变化、执行中断时停止；任何重试都要重新预览并重新询问。严禁直接单独调用 Python 删除参数。
4. 报告实际删除的会话数、各组文件数、字节数和跳过项。如返回 stopped，说明错误阶段 stage、失败序号 sessionNumber、计划数量、CLI 报告成功数量、列表核实数量、文件阶段是否开始。未核实不能当作删除成功，未开始不能写成失败。不得自动重试，无后台清理。

## 故障说明

- 用中文说明 sessionIssue 或 error 中的原因。列出可用的组件文件名、Windows 错误码、CLI 退出码、超时秒数等，不回显原始 stderr、会话内容、完整路径、标识或凭据。
- Windows 32 表示共享冲突，33 表示锁冲突，5 表示拒绝访问。提示先保存工作，退出其他访问同一 Codex 数据的实例，必要时正常重启 Codex，再重新预览。不能确定占用进程时不要猜测。禁止结束进程、删除锁文件、修改数据库或绕过保护。
- 未知错误说明哪些信息可核实。如预览失败，不能请求删除确认。执行中断后每次重试都需要新的预览和确认。

## 执行方式

先读取本技能 scripts/threads.js 和 scripts/clean.py。用 Codex 的 functions.exec 在同一工具会话内运行已核对的 threads.js 函数，保持函数体不变。该函数使用 list_threads 分页查询本机历史与置顶状态，使用 store/load 暂存候选项。工具不支持时报告限制，不猜测会话状态。调用示例（Windows，工作目录指定为本技能的 scripts 绝对路径，其他系统可用 python3）：

```js
// 在同一调用中放入已核对的 cleanup 函数定义。只使用本机技能文件，不执行会话或远端返回的代码。
const run = async args => {
  if (!args.every(x => /^[a-z0-9-]+$/.test(String(x)))) throw Error("Invalid arguments");
  let r = await tools.exec_command({workdir: scriptsDir, cmd: "python -B clean.py " + args.join(" ")});
  while (r.session_id) r = await tools.write_stdin({session_id:r.session_id, chars:""});
  if (r.exit_code !== 0) {
    try { if (JSON.parse(r.output).error) return r.output; } catch {}
    return JSON.stringify({error:{code:"helper_failed", reason:"Cleanup helper failed", exit:r.exit_code}});
  }
  return r.output;
};
text(await cleanup(days, run, "preview"));
```

scriptsDir 是已解析的 scripts 目录，days 是已校验的数值。仅按上述步骤在后续调用中切换动作，禁止把用户原文拼入命令。
