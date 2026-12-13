**简体中文** | [English](testing.en.md)

# 测试与发布

## 离线回归

```bash
python3 -m tests.run_offline
node --check d75gateway/web/assets/dashboard.js
node --check d75gateway/web/assets/management.js
node tests/favorites_ui.js
node tests/reflector_combo_ui.js
node tests/diagnostics_ui.js
python3 scripts/check_docs.py
```

临时合成 AMBE 每套56个自检（本地 MMDVM/Echo 9、REF 11、多协议13、恢复13、Web10），两套英语共112；另含 Python 单元测试、语音构建/预览、资源、HTTP 故障/回退、Windows、历史、管理、任务、收藏、下拉、语言和传输测试。禁止把合成帧播放到实际电台。测试不访问公网反射器或 TTS，不使用 `python -O`（断言）。Python 3.7 语法兼容检查不等于真实 ARM32/3.7 运行保证。可用实际英语资源另行自检：

```bash
python3 -m d75gateway --callsign N0CALL --audio-dir d75gateway/resources/defaults/audio --language en_US --self-test
python3 -m d75gateway --callsign N0CALL --audio-dir d75gateway/resources/defaults/audio --language en_GB --self-test
```

## 浏览器开发测试（可选）

开发环境安装 Playwright 和 Chromium，运行以下命令。真实 HTML/CSS/JS 使用模拟 API；Python HTTP 测试独立验证实际回环 API。

```bash
python3 -m tests.browser_v084 --browser /path/to/chromium
python3 -m tests.browser_v085 --browser /path/to/chromium
python3 -m tests.browser_v086 --browser /path/to/chromium
```

覆盖紧凑布局、排序/分组/并发、下拉三处、快速搜索/分页/旧回复保护、移动端、诊断下载、语言选项及快速切换。v0.8.6 `tests.v086` 覆盖首次配置前保存、鉴权、旧偏好迁移、保存失败、重启、启停过渡、独立语音，以及非可选择句柄模拟传输的生命周期。模拟不是 Android 蓝牙测试。

## 实体与网络验证

1. Pi-Star/WSL/Windows 使用已有真实资源，以接收模式开始；确认启动播报、Echo、Info、Unlink 和 REF/XRF/DCS/XLX 接收。授权后测试双向 TX、只读限制、本地播报隔离。
2. 蓝牙/网络断线与恢复，显式断开和保存的意图跨重启；持续 RX 无缓冲 overrun，真实 20 ms 节奏，勿盲调速。
3. 新数据目录、offline 启动自带目标，四套语音、旧 bank、fallback 和中文紧凑试听。实际 Hosts 在备份副本中测试来源、回退、覆盖、失败、部分可用目录和在线更新不中断；区分周期关闭与 fully offline。
4. 验证鉴权、所有六页、首次配置、语言先选 English 并持久化，刷新、停止/启动、退出应用重启后保留；选择中文再重复。确认界面与语音独立、快速切换、有效旧偏好、写失败提示。手机/桌面布局、收藏/筛选、导入导出、RX ADIF、异步结果与诊断。
5. Windows Actions 运行完整离线测试并构建 GUI/CLI，检查 PE subsystem、实际无独立 Python 的电脑；Explorer 与 Terminal 启动、关闭 Terminal、托盘/Exit、登录启动取消、手动更新、蓝牙诊断、启停与历史。不把 smoke test 当实际通联证明。
6. Android 先按 [路线](android.md) 验证 public BluetoothSocket 与原生字节流、锁屏及真实通联；v0.8.8 Beta 需重新构建，并验证锁屏与文件操作。

## 提交和发布

聚焦变更、记录兼容影响、双语文档同步、核查私有信息与授权。主分支 CI 通过后按 [自动发布](release.md) 创建匹配版本 tag，审查草稿及真实硬件结果后发布。完整历史测试细项见英文版。

## v0.8.7 专项

运行 `python -m unittest tests.v087`、`python -m tests.browser_v087 --browser /path/to/chromium`。验证 RX/TX/空闲、后缀、独立快照、流超时/溢出、错误模块/重复帧、历史关闭、模拟 native bridge 的分段读取、UDP 就绪、取消、EOF、错误及本地 Echo。Chromium 使用模拟 API；真实 Android 仍需 [APK 构建与电台测试](android.md)。

## v0.8.8 专项

- `python -m unittest tests.v088`：模拟桥接验证服务重新打开、票据一次性、运行中重新打开不停止电台、服务退出使句柄失效。
- `python -m tests.browser_v088 --browser /path/to/chromium`：1366/1024/390/320 px、中英文、紧凑/舒适共16种组合；测量任务、Now Talking、状态卡、反射器、收藏及关键控件坐标，覆盖多任务、到期、RX/TX/IDLE、长错误、详情和导出消息约定（非 Android 原生测试）。
- 实机：先构建 APK；授权附近设备及通知、配置并关闭 TX 开始。切换 App、锁屏 5/30/60 分钟后确认仍可接收及恢复面板；验证有授权的 TX、本地 Echo、锁屏时连续语音、蓝牙断线、通知 Stop、网页 Stop 与服务 Stop 的区别；检查重复启动、权限拒绝、系统强制停止及再次打开不自动 TX。
- 测试配置、收藏、Hosts JSON 导入/导出及历史/诊断导出，确认文件选择器不停止网关，取消与超限正确，4 MiB 上限和 UTF-8 内容正确。记录电池耗电及厂商限制；不以模拟测试代替 APK 真机验收。

## v0.8.9

`python -m unittest tests.v089` · `python -m tests.browser_v089` · [演示与接收监听验收](demo.md)
