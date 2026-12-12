**简体中文** | [English](release-notes-v0.8.6.en.md)

# D75Gateway v0.8.6

## 主要更新

- 顶部 **简体中文 | English** 并列按钮，登录与首次配置即可切换；当前语言高亮、即时翻译控件与状态。原始日志/自由格式错误保持原文。
- 默认中文；有效旧设置迁移，管理应用的 `ui-language.json` 独立于电台、收藏和 AMBE，认证后持久化，停机及重启恢复。未登录选择暂存至登录，保存失败明确提示。直接 CLI Web 默认使用 `DATA_DIR/web.json`。
- 中英文文档及 Windows 发布指南提供双向链接，历史英文全文保留，部分中文历史/开发文档采用精简版；新功能同时说明。
- `RadioTransport` 可注入接口为 Android 准备。原生桌面 backend 保留 channel 2、平台锁与等待策略、连接超时及既有 20 ms 节奏。新增模拟非可选择 stream 测试；本版无 APK。
- 保留已有协议、4 套默认语音、3,010 个默认反射器、收藏顺序、输入下拉、诊断、Windows GUI/CLI 和 Draft Release。

## 升级

停止旧网关，备份运行目录，应用 v0.8.5→v0.8.6 patch 或更新源码，保留原私有目录。运行 `python -m tests.run_offline`、`python scripts/check_docs.py` 及 JS 检查，刷新浏览器。确认 CI 后推送 `v0.8.6` tag，草稿审查后发布。

## 验证与限制

维护者已报告 v0.8.5 实测通过。本版离线、回环 API、模拟 stream 与真实 Chromium（模拟 API）测试不证明 Windows EXE 或 Android 实体可用，须另做构建与电台验证。Android Preview 目标为 v0.8.7；呼号查询、国家地区、持久质量历史、自定义播报及更多界面语言延后。默认资产分发授权仍需确认。详见 [测试](testing.md)、[Android 路线](android.md)。
