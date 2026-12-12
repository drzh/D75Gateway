**简体中文** | [English](configuration.en.md)

# 管理模式配置

Windows 启动器与 Linux/WSL 无图形界面管理模式共用私有配置和回环 HTTP 服务；直接 CLI 的显式参数仍独立。

```bash
python3 -m d75gateway --web-ui --data-dir "$HOME/.local/share/d75gateway"
```

打开输出的 URL，从私有 token 文件取得登录令牌；远程 Linux 使用 SSH 隧道。可选 `--web-port`、`--no-auto-start`、`--open-browser`。同一数据目录只能由一个管理实例占有；若端口冲突请停止旧进程或选择新端口。

## 首次使用

1. 顶部点击 **简体中文** 或 **English**。新安装中文默认，有效旧偏好继承。登录后可在尚未保存电台配置时保存语言。未登录的选择暂存在浏览器，登录成功后写入服务器；写入失败会提示。
2. Settings 输入合法呼号、TH-D75 Classic 蓝牙地址及可选启动反射器；Windows 可以选择已配对设备。先完成操作系统配对，桌面使用 RFCOMM channel 2。
3. 网络 TX 默认禁用；只有确认授权才勾选。保存不启动电台或发送数据，点击 Start 后生效。Stop 释放电台而保留 Web 服务。
4. 修改电台配置先 Stop；播报语言、模式和收藏可在运行或停止时修改。普通话旧通用选项迁移为明确可用语音。

| 文件 | 内容 |
|---|---|
| `config.local.json` | 电台配置 |
| `ui-language.json` | 管理应用独立界面语言（v0.8.6） |
| `web.json` | 收藏、播报语言与模式（保留旧 schema） |
| `state.json` | 连接意图 |
| `web.token` | 私有令牌 |

有效旧 `web.json` 中语言首次迁移。已选语言不随呼号、启动或停止、更改语音而变化；保留相同数据目录即可跨重启恢复。直接 CLI Web 使用 `--web-settings-file`（默认 `DATA_DIR/web.json`），与管理模式独立。显示密度和收藏自动排序模式为浏览器本地偏好。

Auto-connect 表示启动应用时自动开启网关，不等于 Windows 登录启动。关闭 Restore last link 后使用启动反射器而不恢复旧状态；空目标合法。历史保留期、Hosts 初始刷新间隔保存在电台配置，实时 Hosts 间隔只在当前运行有效。禁用历史不删除已存在的文件。

配置导出/导入不包含 token，且关闭 TX；包含呼号与地址，请私下保管。Reset 恢复编辑默认值，须再次保存。损坏配置保留原件，明确修复时备份。不要手动编辑运行中的 JSON。管理服务仅 `127.0.0.1`，短期一次性票据或私有 token 登录，无 Web PTT，不暴露公网。
