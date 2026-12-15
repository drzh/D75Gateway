**简体中文** | [English](deployment.en.md)

# Linux / Raspberry Pi 独立部署

适用于普通 Debian、Ubuntu、Raspberry Pi OS（含 ARM32/ARM64）及支持 systemd 的 WSL。需 Python 3.9+、Classic RFCOMM 与可用蓝牙控制器。核心兼容旧 Python 的离线测试不代表所有旧系统可部署。本安装器不支持或修改 Pi-Star。以普通用户运行；不要 sudo 运行安装器或整个网关。

## 安装

解压本版源码包；推荐使用同版本的已构建 wheel（无需联网下载 Python 依赖）：

```bash
sudo apt install python3-venv python3-pip python3-setuptools python3-wheel bluetooth util-linux
bash scripts/install_linux.sh --wheel /path/to/d75gateway-0.9.1-py3-none-any.whl
```

若系统已有符合 pyproject 要求的构建工具，可省略 `--wheel` 从本地源码构建；否则使用发布的 wheel。默认安装但不启动、不启用服务。无用户 systemd 的环境使用 `--no-service`，此时不修改服务。`--enable` 启用登录时启动，`--start` 立即启动管理服务，二者需显式提供。

| 目录 | 用途 |
|---|---|
| `~/.local/share/d75gateway-app/releases/` | 版本化独立虚拟环境 |
| `~/.local/share/d75gateway-app/current` | 当前环境链接 |
| `~/.local/share/d75gateway/` | 私有运行配置、Hosts、语音、日志与历史 |
| `~/.config/systemd/user/d75gateway.service` | 用户服务 |

## 首次使用

```bash
systemctl --user start d75gateway
systemctl --user status d75gateway
cat ~/.local/share/d75gateway/web.token
```

本机浏览器打开 `http://127.0.0.1:8765/`，使用私有令牌登录；配对电台后在 Settings 配置呼号和蓝牙。保持 TX 禁用进行接收测试。首次安装未配置时只运行管理服务，不启动电台。只有显式保存了自动连接设置才在后续管理服务启动时连接电台；独立 TX 授权规则不变。没有真实设备的演示：

```bash
~/.local/share/d75gateway-app/current/venv/bin/python -m d75gateway --demo --port 0 --demo-profile qso
```

远程 Pi 建议在电脑用 SSH 隧道，避免暴露 Web 管理端口：

```bash
ssh -L 8765:127.0.0.1:8765 USER@PI_ADDRESS
```

## 无人值守与日志

```bash
systemctl --user enable d75gateway
loginctl enable-linger "$USER"
systemctl --user start d75gateway
journalctl --user -u d75gateway -f
```

启用 linger 可能需要管理员授权。该设置让用户服务在无人登录时运行；用户应先确认蓝牙权限和配置。关闭服务用 `systemctl --user stop d75gateway`；关闭自启用 `systemctl --user disable d75gateway`。服务失败时 systemd 尝试重启，网页 Stop Gateway 不会关闭管理服务。

无 systemd 时手动运行：

```bash
~/.local/share/d75gateway-app/current/venv/bin/python -m d75gateway --web-ui --data-dir ~/.local/share/d75gateway
```

## 升级及回滚

先停服务及任何手动运行的同一数据目录实例，备份运行数据，再在新源码中运行安装器。新环境安装及检查成功才切换 current，旧环境保留；不要删除历史数据。旧版使用其他 `--data-dir` 时先停止全部实例，再手工迁移所需文件（不自动迁移旧包目录）。要回滚，停止服务后将 current 链接恢复到选定旧版本目录，再重新启动。保留用户的 systemd drop-in；安装器拒绝覆盖不同内容的主 unit。删除安装目录前先 disable/stop；数据目录需另行确认再处理。

真实 systemd 启动、Pi 蓝牙权限、开机运行及长时间通联仍需实体验收。另见 [可选解码器](decoder.md) 与 [发布流程](release.md)。

## 构建依赖

推荐 `--wheel` 离线升级。源码构建可指定 `--build-python /path/to/venv/bin/python`（需 setuptools >=61、wheel、pip），或显式使用 `--install-build-deps` 在临时隔离虚拟环境安装依赖（需联网）。[本地解码](decoder.md)。
