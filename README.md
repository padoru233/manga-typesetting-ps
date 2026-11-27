# manga-typesetting-ps

用 Photoshop 和 LabelPlus 完成漫画汉化的导入、清字、背景修补、嵌字和逐页校验。支持网点对相、渐变与线稿续接，以及可编辑蒙版回贴。

## 使用

1. 将本仓库放到本地 Codex 技能目录，文件夹名使用 `manga-typesetting-ps`。
2. 在 Codex 中调用 `$manga-typesetting-ps`，并指定已打开的 PSD、页码或话数目录。
3. 单页任务会针对当前页操作。需要整话导入时，由本机 Photoshop 中已安装的 LabelPlus 脚本执行。

Windows 优先使用 Photoshop COM 的 `DoJavaScript` 执行 JSX。已有且支持所需操作的 Photoshop MCP 也可使用。碰到阻塞弹窗时可通过界面解除，再回到脚本通道。

本仓库包含技能文档与 Codex 界面配置。Photoshop、LabelPlus、动作和字体由使用者自行准备。

从 [SKILL.md](SKILL.md) 查看完整流程，从 [自动化与中断恢复](references/fast-execution.md) 查看脚本接口和保存检查。
