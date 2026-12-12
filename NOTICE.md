**简体中文** | [English](NOTICE.en.md)

# 协议来源及授权声明

D75Gateway 是独立 Python 网关实现，参考公开协议/实现：

- [MMDVMHost](https://github.com/g4klx/MMDVMHost)
- [ircDDBGateway](https://github.com/g4klx/ircDDBGateway/tree/master/Common)（ConnectData、HeaderData、AMBEData、PollData、DPlusHandler）
- [DroidStar](https://github.com/nostar/DroidStar)（REF）
- [XLXd](https://github.com/LX3JL/xlxd)（DCS / DExtra）
- [D75Link](https://github.com/jflozanor/d75link)（行为参考）

上述引用不代表已完成代码来源、版权或专利审计。项目未有统一许可证，公开仓库本身不等同于允许再利用、修改或再分发。源码包不有意包含完整第三方源码、D75Link 二进制、真实抓包或声码器程序。TTS、FFmpeg、xombe 为独立可选开发工具。

## 默认资源

维护者提供 `audio.zip` 和 `hosts.zip`，自 v0.8.1 原样保留四套 AMBE/INDX、三张活动 Hosts 及三张上游参考表，共14个文件。不含运行锁、旧备份、刷新状态。英文语音此前来自 ircDDBGateway/Pi-Star 安装；中文使用 Edge TTS / xombe 流程；Hosts 刷新元数据指向 Pi-Star HTTPS。未提供独立的资产许可证或再分发许可。维护者要求纳入仓库并不能证明拥有第三方公开分发权。发布前审查版权、TTS 条款、声码器相关权利和 Hosts 授权；详见 [资源](docs/resources.md)。

## Windows 构建依赖

Windows EXE 嵌入 CPython，并采用 PyInstaller；Tkinter/Tcl/Tk、pystray、Pillow 用于启动器及可选托盘。构建会收集可用的许可/通知文件（含适用时的 six）。请审查相应原始许可及 PyInstaller bootloader 例外。核心不增加强制第三方运行包。Android Preview 构建尚未验证，需另行审查依赖和资源授权。

本页为中文说明，不替代第三方原始法律文本；完整英文声明见 [NOTICE.en.md](NOTICE.en.md)。

## Android Preview 构建依赖

Android 工程使用 Kotlin、Android Gradle Plugin、Chaquopy 17.2 与嵌入 CPython 3.13。参见 [Chaquopy](https://chaquo.com/chaquopy/) 与 [其源代码及许可](https://github.com/chaquo/chaquopy)。Debug 签名构建仅用于测试，发布前需审查运行时、依赖许可通知及上述默认资产分发授权。
