**简体中文** | [English](release-notes-v0.8.8.en.md)

# D75Gateway v0.8.8

## 稳定布局

任务栏固定摘要，任务列表独立悬浮滚动。通联状态、错误与提示使用预留字段，RX/TX/空闲和任务完成不再改变主要模块位置。长信息可打开详情；保留中英文、紧凑/舒适和响应式布局。

## Android Beta

新增 connectedDevice 前台服务、通知栏打开与停止、partial wake lock、独立 Activity 生命周期及新的一次性票据。设计支持锁屏及切换应用后继续运行，实际效果取决于系统和手机，仍须实体测试。新增系统文档选择器 JSON 导入、配置/收藏/Hosts/历史/诊断导出（单次 4 MiB）。应用 ID、共享协议、语音时序及 TX 明确授权不变。

合并 v0.8.7 Android SDK CI 和资源权限两项热修复。保留原 workflow/artifact 名称；APK 尚未在开发环境编译。详见 [Android Beta](android.md)。

## 升级及验证

备份运行数据，停止服务，从已应用两项热修复的 v0.8.7 使用对应增量补丁，或使用完整源码。未应用热修复时使用基础 v0.8.7 补丁。执行 `python -m tests.run_offline`、`python scripts/check_docs.py`，可运行 `python -m tests.browser_v088 --browser /path/to/chromium`。维护者已报告上一版测试通过；本版仍需 Windows 和 Android 构建/实机回归。Callsign Lookup、国家地区、长期质量历史、固定签名及网络切换专项验证延后。推送 `v0.8.8` tag 后检查 CI、默认资源授权与 Draft Release。见 [测试](testing.md)。
