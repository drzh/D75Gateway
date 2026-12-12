**简体中文** | [English](AGENTS.en.md)

# 仓库开发约定

完整且同样适用的英文约定见 [AGENTS.en.md](AGENTS.en.md)。

- 修改前阅读 [架构](docs/architecture.md) 与 [测试](docs/testing.md)。核心仅依赖标准库，兼容 Linux/Pi-Star Bullseye ARM32、Python 3.7+、Windows x64 Python 3.12；托盘与 PyInstaller 属于可选构建依赖。
- 保留 RFCOMM channel 2、50 ms header gap 和 20 ms 语音帧调度，不产生追赶突发；Windows 高精度时钟及分 provider select 保持不变。
- Runner 独占蓝牙/UDP；Web 使用有界队列。DNS、HTTP、fsync、SQL、日志和监控不得阻塞实时语音循环。
- 保留期望/确认状态、拒绝及显式断开；收到匹配确认前不能报连接成功；TX 明确授权并遵循 OKRO。Echo、本地播报不转发公网；无 Web PTT。
- 保留 CLI、状态 JSON 与私有数据；禁止程序修改 Pi-Star 系统服务或挂载。Windows 管理仅回环；GUI/CLI PE 子系统分离，自动启动自愿、更新手动。
- 异步任务按 ID 跟踪真实结果，语音以本地发送、Hosts 以目录应用、启停以线程实际变化为准；保留超时和取消。
- 默认资源原样跟踪，运行副本独立；禁止提交用户抓包、MAC、呼号、令牌、数据库、未批准资产。刷新必须先验证所有下载，保留自定义、失败保留可用目录；仅授权 HTTPS，标识 D75Gateway，不绕过访问限制。中文间隔优化在离线 PCM 实现。
- 历史仅本地元数据，不含音频/慢数据；ADIF RX 为观察而非 QSO。诊断 JSON 明确白名单，无私有日志或自动上传。
- 保留收藏顺序、并发比较保护；自动排序只改变显示。共享可编辑下拉框仅填充字段，仍需 Link/Add/Save；候选项不是在线证明。保持 CSP、鉴权、文本渲染和紧凑响应式布局。
- 中英文文档同步更新，中文默认、双向链接。语言独立于电台/播报，迁移有效旧值，写入失败要报告，禁止旧轮询覆盖新语言。
- Android 依赖隔离于共享核心。传输接口负责独占、关闭、有界 I/O 与就绪检测；不假定原生句柄可 select。Android Preview 使用公开 SPP UUID 候选及有界 native bridge；尚未完成真实 APK/电台验收，不宣称实际 Android 可用。Android Beta Service 独立持有网关；退出 Activity 不停止，显式 Stop 后释放蓝牙及唤醒锁，禁止开机/进程自动重启电台。不以模拟测试代替硬件。
- 更新聚焦模块和回归；运行 `python3 -m tests.run_offline`、对应 JS、文档检查，实际 Windows/电台验证另行进行。合成数据不证明真实声音质量。Draft Release 需审查第三方授权，不覆盖已发布版本。
