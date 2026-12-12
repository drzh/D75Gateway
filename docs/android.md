**简体中文** | [English](android.en.md)

# Android Preview 与后续路线

v0.8.7 提供 Android Preview **源码与构建流程**。当前开发环境未构建 APK、未安装运行，也没有真实 Android / TH-D75 通联验证。目标 Android 10+（API 29）ARM64；无需 Root、Termux、BlueDV 或外部 Python。应用 ID `org.d75gateway.preview`。

## 构建与安装

1. 推送源码后打开 [GitHub Actions](https://github.com/drzh/D75Gateway/actions)，选择 **Android Preview APK → Run workflow**，也可通过 `v0.8.7` tag 触发。构建成功后下载 `D75Gateway-Android-arm64-preview` artifact，解压取得 APK。默认不将实验 APK 自动上传 Release。
2. 或在 Linux 构建机安装 JDK 17、Gradle 8.10.2、Android SDK platform 35 / build-tools 35.0.0、Python 3.13，然后执行 `bash scripts/build_android.sh`。使用 AGP 8.8.2、Kotlin 2.0.21、Chaquopy 17.2.0（嵌入 Python 3.13）。输出 `dist/D75Gateway-Android-arm64-preview.apk`。
3. 仅测试用 debug 签名；从可信构建获取 APK。不同 CI 构建机的 debug 签名可能不同，导致无法覆盖安装；备份收藏、配置后再处理，卸载会删除私有数据。固定正式签名后续实现，禁止提交密钥。

## 首次实体测试

- 在 Android 系统蓝牙设置中配对 TH-D75，电台设为蓝牙 Reflector Terminal Mode / DV Gateway。断开其他网关对电台的连接。
- 打开 Preview，点击“打开控制面板”，按需授权附近设备权限。保持 App 可见；锁屏、回到桌面或切换到其他 App 会请求停止，重新打开后需手动启动。此版本不是 Foreground Service，不保证后台运行。
- 首次 Web 配置：输入合法呼号、选择配对设备/填写 MAC，初始反射器留空，保持 TX 关闭。保存后手动 Start。确认蓝牙状态，先通过电台 Echo 指令测试本地回放，然后逐项验证 REF/XRF/DCS/XLX 接收；仅在授权时启用网络 TX，验证双向语音、连接丢失、重复连接、退出和 20 ms 节奏。
- SPP UUID `00001101-0000-1000-8000-00805F9B34FB` 是**候选数据通道**，并未证明它对应 TH-D75 的 RFCOMM channel 2；如失败，报告应用日志及电台设置，不使用隐藏固定 channel API。蓝牙连上也不等于网关协议已工作。

## 实现及限制

`AndroidRadioTransport` 复用共享 runner 和现有协议，Kotlin `RadioBridge` 调用公开 BluetoothSocket，连接轮询最多 10 秒，阻塞读放在原生线程，32×4096 字节上限队列溢出断开，写等待最多 500 ms，关闭取消 I/O。Python 对不具备 fileno 的原生对象轮询，独立检查 UDP 就绪。实际端到端时延、吞吐和电池消耗尚待测量。模拟原生接口的离线测试验证了分段读取、连接取消、EOF、写异常、共享 Echo、启动/停止及回环鉴权，不代表实际蓝牙已通过。

前台 WebView 仅允许随机端口的 `127.0.0.1` HTTP 源，通过一次性票据获取 bearer token，无 JS 原生接口、无远程监听。应用数据保存在私有 `files/gateway/` 中；语言、收藏、Hosts、历史复用桌面格式。保持 TX 明确授权；无手机麦克风/额外 AMBE 声码器。WebView 文件上传/下载、完整 Android 生命周期、多网络切换与省电策略未验收。首次测试建议保持屏幕点亮。

| 版本 | 验收目标 |
|---|---|
| v0.8.6 | 传输接口、双语和语言持久化 |
| v0.8.7 Preview | 本版源码、独立 APK 构建与真实蓝牙/Echo/反射器验证 |
| v0.8.8 Beta | 完善 WebView/配置/文件操作、connectedDevice 前台服务、锁屏测试 |
| v0.8.9 RC | 网络切换、自动重连、耗电、长期稳定性与固定签名 |
| v0.9.0 | Windows/Linux/Android 正式支持（须通过硬件验收）、Linux 安装器/systemd |

参考 [Chaquopy Gradle 文档](https://chaquo.com/chaquopy/doc/current/android.html)、[BluetoothSocket](https://developer.android.com/reference/android/bluetooth/BluetoothSocket)、[前台服务类型](https://developer.android.com/develop/background-work/services/fgs/service-types)。发布前审查 [授权声明](../NOTICE.md)。
