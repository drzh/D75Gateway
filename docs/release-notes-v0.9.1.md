**简体中文** | [English](release-notes-v0.9.1.en.md)

# D75Gateway v0.9.1

- Windows、Linux/WSL、Android ARM64 本地解码器一键配置，复用已批准的 mbelib-neo 2.2.0。桌面自检后持久化配置，加载错误可诊断。不捆绑声码器。
- Android 私有 APK 显式打包，公开发布拒绝包含解码库的 APK。保留 Secure RFCOMM 默认方式。
- Windows Demo 可重开原网页并发放新票据；启动器和托盘随当前界面语言切换。Demo API v1 不变。
- Linux 安装器构建依赖检查、支持现有虚拟环境或显式创建隔离环境；修复浏览器 CSP 回归测试。

v0.9.0 由维护者确认三平台真实监听通过。v0.9.1 仍需原生 EXE/APK 构建、实机、长时间运行、Android 锁屏、Pi 以及分发权验收。不包含视频生成器集成和 Pi-Star。原有离线 Demo 保留。

参见 [解码器](decoder.md)、[部署](deployment.md)、[Android](android.md)、[Windows](windows-launcher.md) 与 [发布](release.md)。
