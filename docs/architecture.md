**简体中文** | [English](architecture.en.md)

# 架构及模块边界

## 核心结构

```text
D75Gateway/
  d75gateway/
    cli.py                 # 参数、启动、自检
    runner.py              # 电台、事件循环、恢复
    radio_transport.py     # 可替换平台传输接口
    platform_io.py         # 桌面锁、读写等待及持久化
    mmdvm.py               # 帧、CRC、时序
    protocols/             # DPlus、DExtra、DCS、XLX、恢复
    sessions/              # Echo、本地与网络会话
    audio.py               # AMBE 播报
    hosts.py / host_update.py / host_overrides.py
    resolver.py / state.py
    history.py / monitoring.py / network_metrics.py
    controller.py / managed_app.py
    ui_preferences.py      # 管理应用界面语言
    launcher/              # Windows GUI、托盘
    web/                   # HTTP、队列及 HTML/CSS/JS
    selftests/             # 五组协议自检
  tests/ / scripts/ / docs/
```

```mermaid
flowchart TD
    CLI[CLI 或管理应用] --> R[Runner]
    R --> T[RadioTransport]
    T --> D[Desktop RFCOMM channel 2]
    R --> S[RecoverySession / WebSession]
    S --> P[DPlus / DExtra / DCS UDP]
    S --> A[AMBE / MMDVM]
    S --> H[History queue]
    HTTP[HTTP worker] --> W[WebControl / bounded task queue]
    W --> R
    U[HostUpdater background worker] --> C[HostCatalog]
    C --> R
```

Runner 独占电台和网络会话，HTTP 不直接发送语音。Session 提供本地 Echo、PTT 优先、50 ms header gap、20 ms 语音节奏；网络子类复用，协议不依赖 Web。MultiLink 延续 DPlus 实现；DExtra/DCS 编码在 `protocols/legacy.py`。RecoveryLink 异步 DNS，RecoverySession 保存期望意图，保持 desired 与 last_confirmed 不同。HostUpdater 后台下载、验证和写盘，runner 仅应用快照，当前通联不强制断开。AMBE 读取四字节头、9 字节帧及 ASCII 索引；TTS 开发工具独立。

Windows 使用原生 RFCOMM，分 provider 等待、命名锁、平台持久化和高精度 `perf_counter`，不改变语音协议。历史完成元数据通过有界队列交给 SQLite 写线程，HTTP 独立读取；监控与日志独立线程。管理应用拥有回环监听和数据目录锁；controller 控制生命周期，启动 CLI/runner 工作线程，停机仍保留只读管理。Tk 与 Web 使用同一 controller。

v0.8.3 `TaskBook` 按 ID 追踪真实结果；连接需 ACK、播报需本地帧完成、Hosts 需新目录应用。`host_overrides` 单独 JSON 层，与刷新锁串行；GUI/CLI 独立 PE 子系统。v0.8.4 `i18n.js`、`favorites.js` 保持 schema-1 数组与并发比较保护，浏览器显示排序不改数据，ADIF 为 RX 观察。v0.8.5 `reflector_combo.js` 使用分页 Hosts、快捷项、防过期回复和内容指纹；`diagnostics.js` 只保留浏览器内存 60 个样本和白名单导出。

## v0.8.6 平台接口与语言偏好

`RadioTransport` 定义 validate、ownership、check_available、connect、readable、devices。`DesktopRadioTransport` 复用原 RFCOMM channel 2、平台锁与等待。`managed_app.application(..., radio_transport=...)` 将注入实例传到 CLI/runner；接口不要求电台句柄有 fileno，协议/会话不导入 Android 依赖。未来 Android adapter 必须负责原生连接、异常转换、有界等待、关闭及停止检查。详见 [Android 路线](android.md)。

`ui_preferences.LanguagePreference` 由 controller 持有，通过已认证 HTTP 工作线程原子保存；与站点配置、语音和收藏独立，有效旧设置迁移。公开登录 HTML 仅提供两值语言标志，不泄露其他配置；前端串行保存并拒绝过期轮询。直接 CLI 使用 WebControl 原有设置文件。

## 修改位置

| 任务 | 文件 |
|---|---|
| 蓝牙与平台 | `runner.py`, `radio_transport.py`, `platform_io.py` |
| 帧/CRC、Echo | `mmdvm.py`, `sessions/local.py` |
| REF/XRF/DCS/XLX | `protocols/`, `sessions/reflector.py` |
| 解析、恢复、连接意图 | `hosts.py`, `resolver.py`, `protocols/recovery.py`, `state.py` |
| 语音生成 | `audio.py`, `voice_builder.py` |
| Web/任务/语言 | `web/assets/`, `web/server.py`, `web/control.py`, `tasks.py`, `ui_preferences.py` |
| CLI/生命周期 | `cli.py`, `controller.py`, `managed_app.py` |

完整模块图及历次架构细节见英文版。测试见 [测试](testing.md)。

## v0.8.7 实时通联与 Android Preview

`RefSession` 在接受 RX Header/启用网络 TX 时记录有界流元数据；随实际帧计数更新，结束时清除。`WebControl.publish` 生成独立快照，HTTP/JS 不接触实时 socket，也不依赖 SQLite。Android `android_transport.AndroidRadioTransport` 用不含 Java 导入的桥接接口实现 `RadioTransport`；Kotlin 管理阻塞 RFCOMM 读取、有界队列、500 ms 写超时、关闭。`android_preview.run` 在前台 Activity 的工作线程运行共享管理应用。见 [Android](android.md)。

## v0.8.8

Android `GatewayService`（connectedDevice、显式启动、START_NOT_STICKY）拥有 Python 管理应用及 partial wake lock；`MainActivity` 仅持有 WebView 和绑定引用。`DashboardSession` 每次打开签发一次性票据，停止前失效。`DashboardFiles` 通过精确回环 origin 的 WebMessagePort 和系统文档选择器导出预定义文件；文件操作不进入电台工作线程。共享 Web UI 保留任务摘要与固定实时字段，详情独立滚动。
