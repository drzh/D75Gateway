**简体中文** | [English](release-notes-v0.8.5.en.md)

# D75Gateway v0.8.5

三处统一可编辑反射器下拉框（Link、收藏、启动配置）：实时过滤前缀、数字、完整模块，收藏/近期快捷项与分页有效 Hosts；键盘、鼠标、触控；选择只填入，不执行 Link/Add/Save。模块不代表在线；未知目标仍可手动输入。Hosts 内容指纹检测同数量变化，拒绝旧搜索响应。System 新增浏览器有界缓冲/抖动曲线、蓝牙状态提示、白名单脱敏 JSON，不上传个人信息。

停止并应用 v0.8.4→v0.8.5 补丁；运行 `python -m tests.run_offline`、`node tests/reflector_combo_ui.js`、`node tests/diagnostics_ui.js`；刷新浏览器，确认 CI 后 push v0.8.5 tag。保留四语音、资源、协议、Windows 双 EXE、20 ms 调度、任务和收藏。曲线非持久历史，外部呼号/地区和更多语言延后；维护者此后报告 v0.8.5 实测通过。资源分发授权仍需审查。完整原发布说明见英文版。
