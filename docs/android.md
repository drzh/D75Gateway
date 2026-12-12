**简体中文** | [English](android.en.md)

# Android 开发路线

**v0.8.6 仅为基础架构阶段，不提供 APK，也不宣称 Android 已支持。** 目标仍是同一仓库、一套 Python D-STAR 核心，以及无需 Root、Termux、BlueDV 或外部 Python 的独立 Android APK。

| 版本 | 验收目标 |
|---|---|
| v0.8.6 | 双语文档、语言保存、可注入传输接口；桌面回归 |
| v0.8.7 Preview | Kotlin + Chaquopy 最小 APK；Android 10+ ARM64（暂定），实测 TH-D75 原生蓝牙、Echo、REF/XRF/DCS/XLX |
| v0.8.8 Beta | 内置回环 WebView、完整配置及私有存储、收藏/历史/语音、connectedDevice 前台服务与锁屏测试 |
| v0.8.9 RC | Wi-Fi/蜂窝切换、断线恢复、耗电/长期稳定、构建签名 |
| v0.9.0 | 通过实体测试后正式 Windows/Linux/Android 统一支持；Linux 安装器/systemd |

## 传输边界（已实现）

`d75gateway/radio_transport.py` 定义接口；`runner.DesktopRadioTransport` 保留原生 RFCOMM channel 2、Windows 分 provider 等待、Linux 排他及 D75Link 安全检查、10 s connect / 0.5 s read/write timeout。`managed_app.application(data, port, radio_transport=adapter)` 注入平台实例，协议、会话、历史和 Web 复用。

- `validate()`：启动前检查能力/权限；`ownership(address)`：独占上下文，退出必释放。
- `check_available()`：每次连接前检查冲突；`connect(address, stopping)`：返回上下文管理器，提供有界 `recv(n)`、`sendall(bytes)`，异常转 OSError，EOF 为空字节，停止时解除阻塞。
- `readable(stream, udp, timeout)`：返回已就绪对象，不能消费帧或假定原生句柄可 select；保留 UDP readiness 与时限。`devices()`：已配对设备列表（name/address），不主动发现。

测试使用不具备 fileno 的模拟 stream 和本地 socketpair，验证真实共享 runner、断线重连、设备列表及独占释放，不调用桌面 Bluetooth API。尚未编写 Java/Kotlin 蓝牙适配、Gradle 工程或运行 Android 仿真/实体测试。

## 下一阶段方案与验收

- Kotlin 原生连接使用公开 `BluetoothSocket` + SDP UUID；标准 SPP `00001101-0000-1000-8000-00805F9B34FB` 是待验证候选，必须确认 TH-D75 实际网关数据服务。禁止依赖隐藏固定 channel API；失败时报告，不猜测协议。
- Python 通过 Chaquopy 嵌入；native bridge 用有界字节流/队列或私有 socketpair，关闭可取消阻塞；只有 runner 发 MMDVM/UDP。不要把所有 Android socket 假定为 Python select 句柄。标准 50/20 ms 节奏无突发。台架测试音频、EOF、连接超时、重连和停止。
- Android 权限按系统版本申请，仅请求必要 Bluetooth/网络/通知；用 connectedDevice foreground service 和可见通知，用户可 Stop。锁屏、Doze、厂商省电及网络切换需真实验证，不能保证永远存活。应用私有 `data-dir`、回环 token 和 WebView 源校验，禁远程 PTT、默认 RX-only。AMBE 编解码由电台承担，不需要麦克风或手机声码器。
- 之后增加 Gradle CI、ARM64 构建、固定受保护签名密钥以支持原地升级；不在 Git 保存私钥。先审查 Chaquopy/Android 依赖和默认资源分发权。

参考（实现阶段需核实适用系统版本）：[BluetoothSocket](https://developer.android.com/reference/android/bluetooth/BluetoothSocket)、[前台服务类型](https://developer.android.com/develop/background-work/services/fgs/service-types)、[Chaquopy](https://chaquo.com/chaquopy/)。
