**简体中文** | [English](wsl.en.md)

# WSL2 安装

WSL2 Linux 进程需要支持 Bluetooth、RFCOMM、USB Bluetooth 的内核。WSL 应用版本和 WSL2 虚拟机架构不同；不使用 WSL 可查看 [原生 Windows](windows.md)。

## 检查 Linux 支持

在支持 systemd 的 Ubuntu/其他 WSL 中：

```bash
sudo apt update
sudo apt install -y bluez usbutils
sudo modprobe bluetooth
sudo modprobe rfcomm
sudo modprobe btusb
sudo systemctl start bluetooth
python3 -c 'import socket; s=socket.socket(socket.AF_BLUETOOTH,socket.SOCK_STREAM,socket.BTPROTO_RFCOMM); s.close(); print("RFCOMM: OK")'
```

创建 socket 成功不证明物理适配器已附接；若模块缺失，先检查内核和发行版。

## 附接 USB 蓝牙适配器

在管理员 PowerShell 安装 usbipd-win，重新打开终端：

```powershell
winget install --interactive --exact dorssel.usbipd-win
usbipd list
```

识别蓝牙适配器的实际 BUSID，替换示例 1-2，勿选择无关设备：

```powershell
usbipd bind --busid 1-2
usbipd attach --wsl --busid 1-2
usbipd list
```

附接期间 Windows 不能同时使用同一适配器；依赖蓝牙键鼠时可用专用 USB 蓝牙棒。重启可能需要重新附接。回 WSL：

```bash
lsusb
bluetoothctl list
bluetoothctl show
```

无控制器时检查 `sudo dmesg | grep -iE 'bluetooth|btusb|firmware' | tail -n 40`，按需重启蓝牙服务。

## 电台配对

先停竞争网关，TH-D75 开配对模式，进入 bluetoothctl：

```text
power on
pairable on
agent on
default-agent
scan on
```

发现电台后用真实 MAC 替换示例：

```text
pair 00:11:22:33:44:55
trust 00:11:22:33:44:55
scan off
pairable off
quit
```

`bluetoothctl info 00:11:22:33:44:55` 检查配对。网关自行开启 RFCOMM，无需一直连接音频 profile；设置 Bluetooth Reflector Terminal Mode 并按 [README](../README.md) 启动。Windows 浏览器通常可访问 `http://localhost:8765`。返回 Windows 时先停网关，再用实际 BUSID 执行 `usbipd detach --busid 1-2`。

参考：[Microsoft USB 设备连接指南](https://learn.microsoft.com/windows/wsl/connect-usb)。
