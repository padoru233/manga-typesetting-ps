# Photoshop 脚本入口

## Windows

在获准访问桌面 Photoshop 的 PowerShell 会话使用。已知沙箱隔离时直接通过宿主的 `require_escalated` 请求对应操作，说明用途。首次探针只读，不启动生产任务。后续调用同样遵守审批。脚本路径相对技能根目录，`$skill` 由当前加载的 `SKILL.md` 实际路径取父目录，不能从工作目录猜测。

```powershell
$ps = Join-Path $skill 'scripts/photoshop.ps1'
$state = (& $ps) -split '\r\n|\n|\r'
$state
```

输出依次为版本、文档 ID、完整路径、saved、宽高 px、ppi、活动层 ID、各顶层的 ID/名称/可见度/边界。无文档或无路径先明确目标。页面助手只操作当前已具名的 PSD。用探针结果核实目标后运行下例。图层 ID、裁剪框及补片边界须换成本页实测值。

```powershell
$docId, $fullPath = $state[1], $state[2]
$target = @{DocId=$docId; Psd=$fullPath}
$work = & $ps -PrepareWork -Psd $fullPath
$init = 'var work=' + (ConvertTo-Json -InputObject $work -Compress) + ';'
& $ps @target -Job ($init + 'return preview(work+"/before",[12,5],[[20,30,260,300],[600,900,740,1060]])')
```

`-PrepareWork` 在当前工作目录下按项目、话数和页名创建独立临时目录，不连接 Photoshop。同一任务复用 `$work`，脚本参数由 `$init` 安全传给 JSX。若目录结构特殊，按目标项目实际层级确定话数目录。每次修订用不同文件名。

`-Job` 是 ExtendScript 函数体。助手自动断言文档、切像素单位、抑制标准弹窗并在 finally 恢复设置。不要把素材文字拼成脚本。可调用以下函数：

- `d` 是当前文档；`layer(id)` 取顶层。嵌套层按父组逐级取 ID。自写操作切换文档后用 `guard()` 再核对目标。
- `preview(绝对路径前缀, 要隐藏的顶层ID数组, 裁剪数组)` 只在临时副本隐藏、合并和裁剪。每个框为原图像素 [左,上,右,下)，文件后缀从 -0.png 开始。用 [] 保留当前可见度，[null] 导出整页。相同状态的多个区域放一次调用。若带字和裸图裁剪相同，传第四个参数作为带字前缀，如 `preview(work+'/024bare',[15],rects,work+'/024text')`，一次复制，先返回当前可见画面路径，再返回隐藏指定层后的路径。两个前缀必须不同。无需另导出带网格整页。
- `place(work+"/patch.png",3,"修图－发梢",[650,920,710,1005])` 用于已确认的硬边透明补片，参数见 [局部修图](local-redraw.md)。置入前核对 PNG 尺寸与像素密度，缺失或不符先用 patch.py 从原生候选重新导出，禁止缩放补片凑尺寸。返回新层 ID 和实际边界。可同次返回修图结果与裸图路径，例如 `var x=place(...); return x+"\n"+preview(...)`。不是透明补片时按实际显露选区创建蒙版。
- 批量排版用 `return layout(function(){ /* 仅在 d 内设置已确认的文字属性与位置 */ })`。自动比较修改前后所有文字层 ID、父组 ID 路径和除换行外的字符，有差异时回到本次排版前并报错。回调内不切文档、不保存，不替代最终导入基线核对。
- 补绘须留存同坐标修前与修后裸图。若修图层在顶层，可先隐藏中文和修图层导出底图，再只隐藏中文导出结果。按 [接缝检查](local-redraw.md) 快速扫描，测点可选。`place` 只检查图层边界和蒙版，`save()` 不检查画面。
- 两遍检查完成才单独调用 `& $ps @target -Job 'return save()'`。保存前核对最新状态，助手只检查文档身份、保存标志与文件存在。不要把保存放进未经检查的写入任务。
- 有补绘时在保存的 8 位 PSD 上运行 `python "$skill/scripts/check_psd.py" $fullPath $baseId $repairId $left $top $right $bottom --text $textGroupId`。传入实际底层、修图层、预期边界、中文组 ID，逐层核验。仅无中文时省略 --text。其他位深、格式或读取失败时用支持该格式的只读脚本核验磁盘图层，不能只看内存。

## 异常与恢复

- 80070005 先区分沙箱隔离与桌面权限，依宿主机制重试只读探针。审批拒绝按实际原因报告，不换通道规避。
- JSX 错误 21/25 查对象与 ES3 语法。枚举动作用 Action Manager，勿用 app.actionSets。仅调用本次用到且实测的动作。新版本或未验证的动作先在临时文档验证。
- RPC_E_SERVERCALL_RETRYLATER、超时或中断先查原调用是否结束，不并行提交或重放。脚本无法处理的弹窗请用户反馈并处理，不切换到界面自动化。恢复后复核路径、ID、历史、图层、可见度、蒙版和保存状态，只补缺失步骤。别累加位移、重复建层、覆盖用户修改或盲删旧层。
- 仅关闭本次自建的临时预览，或本次打开且已确认保存的生产文档。原位 PSD 不展平、不改尺寸。临时副本关闭用 `SaveOptions.DONOTSAVECHANGES`。
