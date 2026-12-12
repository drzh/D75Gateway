**简体中文** | [English](troubleshooting.en.md)

# 故障排查

- Windows 10050：确认蓝牙启用且未被 WSL USB passthrough 占用，停止其他电台程序。创建 socket 成功不证明连接成功。
- 10051：检查终端模式、地址、两端配对；切换 WSL/Windows 可能留下失效密钥，清除双方旧配对后重新配对，不必重置电台。原生 RFCOMM 不依赖虚拟 COM。
- RX 中断：检查 Windows 高精度计时修复、overrun 和 frame interval；不要盲目增速或扩大缓冲。
- Web：停止电台仍有管理服务；使用私有 token，远程 Linux 走 SSH 隧道，检查端口冲突。HTTP 不公开。
- 语言：顶部 English/简体中文；登录后保存，检查 `ui-language.json`（管理模式）及写权限。保存失败不会声称持久化成功。直接 CLI 使用 Web 设置文件。
- 缺失语音/Hosts：默认种入缺失资源，不覆盖用户文件；检查路径/权限，[运行资源](resources.md)。
- 诊断：先 Stop，再运行 `D75Gateway-CLI.exe --bluetooth-check ADDRESS`，查看私有 `gateway.log`。分享前脱敏，System 可下载白名单报告。
