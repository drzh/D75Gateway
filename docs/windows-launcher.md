**简体中文** | [English](windows-launcher.en.md)

# Windows 原生启动器

默认 `D75Gateway.exe` 打开小型 Tk 窗口及独立回环 Web 管理服务，首次引导配置站点；有效旧配置可按设置自动启动。Start/Stop 控制 worker，不控制 Web 服务。停止可能等有界 socket 或 Hosts 操作完成，不应强杀正在正常退出的程序。

Open Dashboard/Settings 通过短期一次性票据打开浏览器，Copy token 支持手动登录。顶部显示简体中文/English 并列按钮，登录后保存至应用私有文件，重启恢复，独立于 AMBE。启动器显示蓝牙、连接、活动、运行时长、进程统计；View Logs 显示有界日志，轮转日志在用户数据目录，勿分享未脱敏信息。

托盘可用时关闭窗口隐藏，恢复后选择 Exit 正常结束；托盘不可用时关闭窗口将退出。GUI 无控制台；`D75Gateway-CLI.exe` 保留 CLI。`--console`、`--console-setup` 为旧命令模式；GUI `--setup` 不自动启动，`--gui-check` 为构建 smoke test。

Start with Windows 仅明确勾选时写用户 Run 项，使用 `--minimized`；取消移除，移动 EXE 后需重新启用。Check for Updates 手动通过 GitHub HTTPS stable release 查询，仅提供打开网页，不自动下载/安装。COM/SPP 不是第二后端，仍用 RFCOMM channel 2。实际 v0.8.8 EXE 和 TH-D75 回归仍需进行。[Windows](windows.md) · [配置](configuration.md)

## v0.9.1 启动器

再点击 Demo 可用新票据重开原演示网页，如原进程已退出则重启。启动器和托盘随界面语言设置切换，原始技术错误保留原文。[解码器配置](decoder.md)。
