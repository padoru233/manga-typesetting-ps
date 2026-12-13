# manga-typesetting-ps

用 Photoshop 和 LabelPlus 完成漫画汉化的导入、清字、背景修补、嵌字和逐页校验。支持网点对相、渐变与线稿续接，以及可编辑蒙版回贴。

## 使用

1. 将本仓库放到Codex 技能目录，文件夹名使用 `manga-typesetting-ps`。
2. 在 Codex 中调用 `$manga-typesetting-ps`，并指定已打开的 PSD、页码或话数目录。
3. 单页任务会针对当前页操作。需要整话导入时，按当前 Photoshop 的安装目录定位 LabelPlus，使用脚本旁的 `ps_script_res/zh.psd` 作为中文模板。

仅用脚本。Windows 通过 Photoshop COM 执行 JSX，禁止电脑操控技能及界面自动化。原版脚本确需交互时由用户完成，随后脚本复核状态。

仓库含 PowerShell/JSX 页面助手和 Python 3 标准库的 8 位 PSD 图层检查脚本。接缝检测另需 NumPy 和 Pillow。Photoshop、LabelPlus、动作和字体由使用者自行准备。

从 [SKILL.md](SKILL.md) 查看完整流程，从 [自动化与中断恢复](references/fast-execution.md) 查看脚本接口和保存检查。
