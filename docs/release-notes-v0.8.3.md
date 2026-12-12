**简体中文** | [English](release-notes-v0.8.3.en.md)

# D75Gateway v0.8.3

Windows GUI/CLI 分离、无 Terminal 启动，安全标准流、启动日志、托盘与显式 Exit。独立任务 ID 追踪实际连接确认、播放结束、Hosts 应用和 worker 生命周期，支持取消/超时。反射器搜索/分页/模块选择、分组收藏、近期连接、独立 Hosts 覆盖和导入导出；登录自动启动可选、手动更新检测。修复 CI/Python 3.9，标签构建 Windows、源码、Wheel 及草稿 Release。

升级前停止并备份运行数据，应用对应 v0.8.2（含或不含 hotfix）补丁，运行 `python -m tests.run_offline`，刷新网页。默认资源、协议、Windows 高精度 20 ms 调度保留。实际 EXE、实体通联和资源授权在该版本交付时仍需验证。完整历史发布细节见英文版。
