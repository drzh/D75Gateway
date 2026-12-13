**简体中文** | [English](demo.en.md)

# 演示、自动化与本地监听

## 运行

```bash
python -m d75gateway --demo --port 8765 --demo-profile qso
```

在同一台电脑打开终端打印的一次性链接（90 秒有效），按 Ctrl+C 退出。Windows GUI 可用 `D75Gateway.exe --demo`，关闭演示窗口即退出。默认仅监听 127.0.0.1。请单独使用演示令牌和浏览器上下文。配置和历史不读写用户目录。演示不连接蓝牙、不执行外部 DNS 或 UDP 连接、不刷新实际 Hosts。屏幕上 TX 表示虚拟数据流。演示与正式网关需分别启动，不能在线切换。

## 自动化契约 v1

自动化可用 `--demo-manual --web-token-file PATH`，令牌为 32 至 128 位 URL 安全字符，Linux 文件权限 600。请求使用 `Authorization: Bearer TOKEN`。POST 使用 JSON 对象和 `Content-Type: application/json`。下表路径均相对 `/api/demo/v1/`，正式模式返回 404。

| 方法 | 路径 | 行为 |
|---|---|---|
| GET | status / scenarios / tasks / events | 快照、场景列表、任务、最近 100 个事件 |
| POST | start / reset / stop | 空对象启动新演示、复位或停止模拟，HTTP 保留 |
| POST | scenario | `{"name":"qso"}` 重置后运行场景 |
| POST | advance | `{"ms":9000}`，每步 20 ms，每次最多 60000 ms |
| POST | event | `{"event":"rx_start","callsign":"N0CALL","reflector":"XLX002A","protocol":"DCS","duration_seconds":15}` |

可用事件包括 bluetooth_on/off、link、unlink、rx_start/stop、tx_start/stop、echo、info、hosts_update、loss、recover、jitter、overrun、cancel（可带 task_id）。使用 GET /api/hosts 查询演示目标，link 使用 target。RX/TX 默认 8 秒，可传 duration_ms（20 至 180000）。TX 使用虚拟本站呼号。事件只在模拟运行时生效。普通面板命令仍走 /api/command，按任务 ID 确认结果。手动模式下发送命令后需推进时钟。复位会清空收藏、任务和状态，保留界面语言。

场景包括 introduction、first-setup、bluetooth、reflector-link、echo-test、qso、hosts-update、tasks、network-jitter、buffer-overrun、reconnect。首次设置仅模拟配置流程，请使用 N0DEMO 和虚拟设备。qso 在 0、9、18 秒分别显示 N0CALL、N0DEMO 和 N0XYZ。虚拟帧使用静音数据，不代表语音质量。

固定 data-testid 包括 page-overview、demo-banner、now-talking、current-callsign、reflector-input、link-button、unlink-button、rx-monitor、rx-volume。其余静态元素沿用 id。面板约每两秒刷新，等待可见状态后截图。安装 Playwright 和 Chromium 后运行 `python -m tests.browser_v089 --video-dir captures`，生成桌面与手机尺寸的无声回归录像。可省略录制参数。

## 接收监听

仅在本机回环面板可用，默认关闭。切换开关仅影响本地接收监听。无麦克风、录音、外部上传或 TX 操作。真实模式只取已发往手台的网络接收帧前 9 字节，不含慢数据。输入和 PCM 队列各最多 10 帧，拥塞时丢弃旧帧。结束、关闭和断线时清空。浏览器为单一播放端，停止拉取约 4 秒后自动关闭。Android 原生输出由服务维持，离开面板前如需静音请关闭监听。

解码器不随包分发。按授权自行构建兼容库，桌面设置 D75_RX_DECODER 为可信绝对路径。Android 在构建前将获准的 ARM64 库 libd75rx.so 和依赖放入 android/app/src/main/jniLibs/arm64-v8a/。接口为无参 d75_reset 和 d75_decode（9 字节 D-STAR AMBE 3600×2400 输入，160 个单声道 8 kHz 小端有符号 16 位样本输出，成功返回 0）。可选适配器 scripts/d75rx.cpp 面向提供 mbe_decodeDStarDVData 的 [mbelib-neo](https://github.com/arancormonk/mbelib-neo)，需自行核对版本和授权。尚未使用真实库编译或验证音质。缺库时开关禁用。

```bash
c++ -std=c++17 -O2 -fPIC -shared scripts/d75rx.cpp -o libd75rx.so -lmbe-neo
export D75_RX_DECODER="$PWD/libd75rx.so"
```

以上为 Linux 示例，链接名称及路径以本地安装为准。先低音量验证，关注长时间 RX 的丢帧、延迟和 20 ms 节奏。
