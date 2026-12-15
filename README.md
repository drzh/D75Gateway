**简体中文** | [English](README.en.md)

# D75Gateway

**版本 0.9.1** · Windows x64、Linux、Raspberry Pi、Android ARM64、WSL2 · [GitHub](https://github.com/drzh/D75Gateway)

## 0.9.1 - 本地解码器部署与启动器修复

- [本地解码器一键配置与持久化](docs/decoder.md)。
- Windows Demo 重开网页、统一界面语言。
- Android 私有解码 APK 显式打包，Linux 安装依赖检查。

[v0.9.1 发布说明](docs/release-notes-v0.9.1.md)。v0.9.0 三平台真实监听已通过维护者实测，新版仍需复测。

## 0.9.0 — 跨平台发布准备

- [Linux 独立安装与 systemd 用户服务](docs/deployment.md)，不支持 Pi-Star 安装。
- Windows GUI 独立演示按钮，两 EXE 实际 HTTP 鉴权自检。
- Windows/Android Tag 统一构建，APK 签名验证、校验和及草稿发布。
- [可选本地解码器构建及自检](docs/decoder.md)，不捆绑声码器库。

[v0.9.0 发布说明](docs/release-notes-v0.9.0.md)。维护者已报告 v0.8.9 验收通过；新版本原生构建及实体测试仍需完成。

## 0.8.9 — 离线演示与可选接收监听

- 用 `python -m d75gateway --demo` 或 `D75Gateway.exe --demo` 演示网关。虚拟电台和反射器复用会话、任务及面板，数据只保存在内存。仅监听本机，不使用蓝牙、实际反射器或公网 TX。
- 11 个演示场景、可步进的时钟、带鉴权的 v1 API、固定选择器与 Playwright 回归。可选录制无声 WebM。详见 [演示与监听指南](docs/demo.md)。
- 常驻双语接收监听控件，默认关闭。浏览器使用 Web Audio，Android 使用服务内 AudioTrack。真实语音需要另装兼容的本地解码器，本包不含解码库。演示使用测试音。
- Android 版本码 809。保留原前台服务，支持默认网络变化后按连接意图恢复、打开电池设置及可选固定签名。旧版返回桌面保持蓝牙已通过用户实测。详见 [Android](docs/android.md)。

[v0.8.9 发布说明](docs/release-notes-v0.8.9.md)

D75Gateway 是为 Kenwood TH-D75 开发的轻量级 D-STAR 蓝牙网关。Linux 使用 Python 3.7+ 与支持 Classic RFCOMM 的蓝牙控制器，核心仅依赖 Python 标准库。原生 Windows x64 版本使用 CPython Winsock 蓝牙接口，用户无需安装 Python 或 WSL。维护者报告 v0.8.9 验收通过，本版需重新验收。macOS 暂不支持。

## 主要功能

- REF (DPlus)、XRF (DExtra)、DCS、XLX（DCS 或 DExtra）；本地 Echo、Info、连接/断开语音播报及蓝牙、网络自动恢复。
- 可持久化连接意图，区分期望目标与实际确认，保留显式断开和服务器拒绝语义。网络 TX 默认关闭，需操作员明确授权。
- 六页 Web 控制面板，中英文即时切换；反射器实时搜索下拉框、模块 A–Z、分组收藏、拖拽排序和最近连接。
- 按任务 ID 更新排队、运行、完成、失败、取消和超时结果，不把进入队列当作连接成功。
- 本地 SQLite 通联流及连接历史、Last Heard、1/7/30 天统计、CSV/JSON 与 RX ADIF 导出（接收观察，不等于双向 QSO）。
- 自带美式/英式英文和普通话男女声四套 AMBE 语音及初始 Hosts；后台 HTTPS 刷新、用户覆盖和导入导出。
- Windows 独立 GUI/CLI、托盘、可选登录启动、私有配置、日志、系统监控与脱敏诊断导出。

## 0.8.8 更新

- 任务栏固定摘要，独立任务详情；实时通联和错误信息预留固定字段，主要模块不随状态跳动。
- Android Beta 将网关生命周期迁至前台服务，支持锁屏、切换 App 后继续运行的设计，通知栏停止及重新打开面板。
- Android 系统文件选择器支持 JSON 导入及导出；合并两项 Android 热修复。
- 详见 [发布说明](docs/release-notes-v0.8.8.md) 和 [Android Beta](docs/android.md)。原生 APK 与锁屏实测待验证。

## 0.8.7 更新

- 总览新增 **实时通联**：当前讲话者呼号、MY2 后缀、RX/TX/空闲、本次讲话持续时间、开始时间、帧数、反射器、目标呼号和路由。直接读取当前已接受的 D-STAR Header，不依赖 SQLite；本地 Echo/播报不算网络通联。
- Android Preview 工程（Kotlin + Chaquopy 17.2、Python 3.13、Android 10+ ARM64）复用共享核心与本地 WebView；仅前台运行，默认关闭 TX，须手动启动。新增 APK 构建 workflow，仍需真实构建、原生蓝牙及电台验证。
- 详见 [发布说明](docs/release-notes-v0.8.7.md) 和 [Android Preview](docs/android.md)。

## 0.8.6 更新

- 全新安装默认中文。控制面板顶部始终并列显示 **简体中文 | English**，不再使用下拉菜单；首次配置前也可切换，登录后保存到应用数据目录，重启自动恢复，语音选择独立。
- 所有用户文档提供中文默认版及英文详细版，并可点击顶部语言链接切换。Windows 发布包保留双语指南。
- 增加可注入的 `RadioTransport` 接口，为未来 Android 原生蓝牙适配奠定基础。Windows/Linux 默认路径继续使用 RFCOMM channel 2，50 ms 首帧间隔及 20 ms 语音节奏不变。

详见 [发布说明](docs/release-notes-v0.8.6.md) 与 [Android 路线](docs/android.md)。

## Windows 快速开始

从 [Releases](https://github.com/drzh/D75Gateway/releases) 或成功的 Actions 构建下载 `D75Gateway-Windows-x64`，解压后双击 `D75Gateway.exe`（GUI，无终端窗口）。`D75Gateway-CLI.exe` 用于命令行诊断。先在 Windows 配对 TH-D75，将电台设为蓝牙 Reflector Terminal Mode；不要让 WSL 或其他程序同时占用适配器/电台。

首次启动打开配置向导，填入合法呼号、蓝牙地址和可选启动反射器，保存后启动。默认仅接收；启用 TX 前确认授权。关闭 GUI 窗口可隐藏到托盘（若托盘可用），Stop 仅停止网关，Exit 才退出管理服务。私有数据保存在 `%LOCALAPPDATA%\D75Gateway`，升级不要删除此目录。具体操作、构建与诊断见 [Windows 指南](docs/windows.md) 和 [启动器](docs/windows-launcher.md)。

## Linux / Raspberry Pi / WSL 快速开始

```bash
git clone https://github.com/drzh/D75Gateway.git
cd D75Gateway
python3 -m d75gateway.resource_setup --install-defaults
python3 -m d75gateway.resource_setup --check
python3 -m d75gateway --callsign N0CALL --self-test
python3 -m tests.run_offline
```

如已下载源码包，解压后进入目录即可。可选 `python3 -m pip install .`。原 `d75_web_gateway.py` 入口仍兼容。默认资源只复制缺少的文件，绝不覆盖用户已有语音和 Hosts。如需持久部署请使用独立可写的 `--data-dir`。

### 管理模式（推荐）

```bash
python3 -m d75gateway --web-ui --data-dir "$HOME/.local/share/d75gateway"
```

访问打印的回环 URL，使用私有 token 登录，配置电台。之后始终使用同一数据目录；无需 GUI 依赖。远程 Linux 请用 SSH 隧道访问而非公开 HTTP。见 [配置](docs/configuration.md) 与 [WSL](docs/wsl.md)。

### 直接命令行运行

先配对 TH-D75 并进入 Bluetooth Reflector Terminal Mode；停止其他网关（含已安装且活动的 D75Link）。使用自己的合法呼号及真实蓝牙地址替换示例。

```bash
sudo python3 -m d75gateway \
  --callsign N0CALL \
  --address 00:11:22:33:44:55 \
  --reflector REF030C \
  --language en_US \
  --state-file /tmp/d75gateway-state.json \
  --network --run
```

默认仅接收；确认接收正常且具备许可后才添加 `--enable-tx`。启动目标必须能通过有效 Hosts 解析。可用的部分目录允许先启动，后台补齐；`--hosts-offline` 禁止下载但仍需本地记录。如果 D75Link 服务状态无法确认，程序拒绝占用电台，不会主动修改服务。

直接模式启用 Web：

```bash
sudo bash -c 'umask 077; test -s /tmp/d75gateway-web.token || python3 -c "import secrets; print(secrets.token_urlsafe(32))" > /tmp/d75gateway-web.token; chmod 600 /tmp/d75gateway-web.token'
```

在上面的启动命令中追加：

```bash
--web --web-bind 127.0.0.1 --web-port 8765 \
--web-token-file /tmp/d75gateway-web.token \
--web-settings-file /tmp/d75gateway-web.json
```

`--web-language en_US` 可设置无已保存配置时的初始语言。未显式指定设置文件时默认 `DATA_DIR/web.json`。`/tmp` 仅适合测试；长期使用选择私有可写的持久目录。远程访问：`ssh -L 8765:127.0.0.1:8765 user@HOST`，再打开 `http://127.0.0.1:8765`；用 `sudo cat /tmp/d75gateway-web.token` 查看令牌。HTTP 未加密，勿将端口暴露到公网。无 Web PTT。

## 管理与维护

- [控制面板、语言、收藏夹及反射器下拉框](docs/dashboard.md)
- [任务反馈](docs/tasks.md)
- [Hosts 管理及自定义覆盖](docs/hosts.md)：默认每 24 小时尝试授权 HTTPS 来源，`--hosts-update-hours 0` 只关闭周期更新，`--hosts-offline` 关闭所有在线刷新。手动维护：`python3 -m d75gateway.host_update --missing-only` 或不带该参数。
- [通联历史及隐私](docs/history.md)：默认保留 90 天，`--history-days 0` 无限保留，`--history-file` 指定路径，`--no-history` 禁用采集而不删除旧文件。
- [语音资源](docs/voice.md) 与 [默认资源](docs/resources.md)：可复用旧 AMBE/INDX，`--allow-no-audio` 允许无语音播报运行；TTS/编码器不是运行时依赖。
- [系统监控与脱敏诊断](docs/monitoring.md)、[故障排查](docs/troubleshooting.md)

## 开发与发布

[架构](docs/architecture.md) · [测试](docs/testing.md) · [自动发布](docs/release.md) · [贡献](CONTRIBUTING.md) · [开发约定](AGENTS.md) · [更新记录](CHANGELOG.md) · [第三方来源与授权](NOTICE.md)

```bash
python3 -m tests.run_offline
node tests/favorites_ui.js
node tests/reflector_combo_ui.js
node tests/diagnostics_ui.js
python3 scripts/check_docs.py
```

提交后确认 CI 通过，再推送与内部版本一致的 `v0.9.1` 标签。工作流构建 Windows 双 EXE、Android APK、源码和 Wheel，创建待审核 Draft Release，不覆盖已发布版本。中英文文档需同步维护，代码标识符、协议和命令参数保持英文。

仓库不应包含私有蓝牙抓包、呼号/MAC、令牌、用户历史或可变运行数据。维护者提供的默认语音/Hosts 为显式打包例外，公开分发授权尚未独立核实。项目尚未选定统一许可证；公开访问本身不等同于开源许可。发布前确认第三方权利与实际 Windows/电台测试结果。
