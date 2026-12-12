**简体中文** | [English](windows.en.md)

# Windows 10/11 x64 原生版本

D75Gateway 使用 Windows Bluetooth Classic 和 CPython Winsock RFCOMM，不需要 WSL、usbipd-win、BlueZ、虚拟 COM、PyBluez 或单独安装 Python。构建端需要 Windows x64 Python 3.12 和 PyInstaller。维护者确认 v0.8.5 测试通过，本版仍需重新验证实际 EXE 和 TH-D75。Windows ARM64、BLE-only、macOS 尚不支持。

## 获取 EXE

GitHub Actions → Native Windows executable → Run workflow → 下载成功构建的 `D75Gateway-Windows-x64`。匹配 Tag 自动准备草稿 Release；手动构建只生成 artifact。解压包含 `D75Gateway.exe`（无控制台 GUI）、`D75Gateway-CLI.exe`（控制台）、双语文档、许可通知及 SHA256。二进制未代码签名，核对来源及哈希，不绕过未知警告。

开发者可在 Windows x64 Python 3.12 环境构建：

```powershell
python -m tests.run_offline
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

执行策略仅限该 PowerShell 进程，请先审查脚本。产物在 `dist\`，终端用户不需构建工具。默认语音/Hosts 内嵌而私有运行数据不内嵌；公开分发前审查权利。

## 配对与启动

1. 停止其他网关。若适配器被 WSL 使用，Windows PowerShell 执行 `usbipd detach --busid YOUR_BUSID`（只在迁移时需要）。
2. Windows 蓝牙设置配对 TH-D75，确认 Classic 并进入蓝牙 Reflector Terminal Mode，不需要虚拟 COM。
3. 双击 GUI，首次打开配置浏览器。顶部并列 **简体中文 | English**，新装中文、旧有效偏好继承。选择语言后独立保存，重启恢复；不改变语音。
4. 输入合法呼号、配对设备或真实地址、可选启动目标。默认只接收，明确授权后才能启 TX；保存并 Start。
5. Open Dashboard 可随时使用一次性票据打开，失败时 Copy token 手动登录。Stop 释放电台但保持管理；托盘可用时关闭窗口隐藏，Exit 才退出。详见 [启动器](windows-launcher.md) 与 [配置](configuration.md)。

## 私有数据与迁移

默认 `%LOCALAPPDATA%\D75Gateway`：

```text
D75Gateway/
  audio/               # AMBE/INDX
  hosts/               # 运行目录、覆盖及快照
  config.local.json    # 电台
  state.json           # 连接意图
  web.json             # 收藏与语音
  ui-language.json     # 管理界面语言
  web.token            # 私有令牌
  history.sqlite3      # 历史
  gateway.log          # 轮转日志
  launcher.lock       # 单实例锁
```

首次运行只复制缺失资源；可用 `D75Gateway-CLI.exe --resources --install-defaults`。迁移 WSL 前停两端程序，复制原 audio/hosts（包含覆盖及上游元数据）；RC1/RC2 语音可直接用。不要公开私有目录、历史和凭证；NTFS 使用用户 ACL 而非 chmod。新增语音后重启。启动器不安装服务、驱动、防火墙、计划任务，正常无需管理员权限；按需审查系统提示。

## PowerShell 命令

```powershell
.\D75Gateway-CLI.exe --version
.\D75Gateway.exe --setup
.\D75Gateway.exe --minimized
.\D75Gateway-CLI.exe --console
.\D75Gateway-CLI.exe --console-setup
.\D75Gateway-CLI.exe --gui-check
.\D75Gateway-CLI.exe --bluetooth-check
.\D75Gateway-CLI.exe --bluetooth-check 00:11:22:33:44:55
.\D75Gateway-CLI.exe --hosts --missing-only
.\D75Gateway-CLI.exe --resources --install-defaults
.\D75Gateway-CLI.exe --resources --check
.\D75Gateway-CLI.exe --help
```

不带地址的 Bluetooth check 只创建 socket；带地址尝试 RFCOMM channel 2 并关闭，不发语音/网络。先停止网关。资源检查严格要求两套英文及 Hosts，缺语音时运行仍可显式允许：

```powershell
.\D75Gateway-CLI.exe --callsign N0CALL --address 00:11:22:33:44:55 --allow-no-audio --run
```

用合法真实呼号和地址替换。`--force-reflector` 须与 `--state-file`、`--reflector` 一起使用；管理模式正常尊重保存的连接意图。`--setup` 不自动启电台，`--console` 保留旧 CLI。损坏配置先备份，仅在有意重新配置时移除 `config.local.json`；令牌须明确修复。PyInstaller onefile 启动解包至临时目录，数据另存；TTS/FFmpeg/xombe 非运行依赖。`--voice-preview` 仅播放已准备的帧。

## 实现与验证

- 命名 mutex 排他、CRT 文件锁、分 Winsock provider 读就绪；`perf_counter` 高精度 Windows 修复保持 50/20 ms 节奏，无追赶突发。文件原子替换，Windows 无 POSIX 目录 fsync，不保证断电元数据持久性。
- GUI PE subsystem 与 CLI 分离；关闭无关 Terminal 不应退出 GUI。实测 Explorer 与 Terminal 启动、关闭 Terminal、托盘/恢复/Exit。错误见 `launcher-startup.log`、`gateway.log`。
- 依次运行 CI 构建、无 Python 机器 smoke test、蓝牙 socket/连接、本地 Echo、登录、语音、各反射器接收及合法 TX、重连、持续接收计时、启停与语言恢复。合成测试不证明实体质量。历史与 Web 均本地，见 [隐私](history.md)。

参考：[Windows Bluetooth](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-socket)、[Winsock select](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-select)、[PyInstaller](https://pyinstaller.org/en/stable/)。
