**简体中文** | [English](release-notes-v0.8.7.en.md)

# D75Gateway v0.8.7

## 实时通联

总览显示当前已接受的 D-STAR 呼号、MY2 后缀、反射器及协议、目标和路由、开始时间、持续时间、语音帧数，区分 RX/TX/空闲/本地活动。结束、超时、连接丢失与停止后清除当前讲话者。保留最近接收记录，不依赖 SQLite 或外部呼号查询。UI 约 2 秒刷新。

## Android Preview

新增 Kotlin + Chaquopy 17.2 / Python 3.13 的 Android 10+ ARM64 源码与独立 APK 构建 workflow，复用共享核心、公开 SPP UUID 候选桥接、私有数据与回环鉴权 WebView。仅前台、手动启动，离开 App 请求停止。尚未实际构建 APK，未确认 TH-D75 原生数据通道；构建成功后从 Actions artifact 取 debug APK。详见 [Android](android.md)。锁屏服务、文件操作、稳定签名和网络切换测试后续完成。

## 升级及验证

停止网关、备份运行目录，应用 v0.8.6→v0.8.7 patch，保留原数据。运行 `python -m tests.run_offline`、`python scripts/check_docs.py`，刷新网页。确认 CI 后推送 `v0.8.7` tag，Windows 构建仍需实体回归。默认资源与底层协议、桌面时序不变；模拟传输和浏览器测试不证明 Android 实体可用。外部呼号查询、国家地区、QRZ 快捷链接及持久化质量历史延后。确认资源及依赖授权后再公开分发。详见 [测试](testing.md)。
