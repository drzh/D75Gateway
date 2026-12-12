[简体中文](wsl.md) | **English**

# Windows Subsystem for Linux (WSL2)

D75Gateway runs as a Linux process inside WSL2. A recent WSL kernel with Bluetooth, RFCOMM and USB Bluetooth support is required. WSL's software version number is separate from the WSL2 VM architecture. For the experimental native Windows backend without WSL, see [native Windows setup](windows.en.md).

## Check Linux support

In Ubuntu or another compatible WSL distribution:

```bash
sudo apt update
sudo apt install -y bluez usbutils
sudo modprobe bluetooth
sudo modprobe rfcomm
sudo modprobe btusb
sudo systemctl start bluetooth
python3 -c 'import socket; s=socket.socket(socket.AF_BLUETOOTH,socket.SOCK_STREAM,socket.BTPROTO_RFCOMM); s.close(); print("RFCOMM: OK")'
```

A working RFCOMM socket does not prove that a physical Bluetooth adapter is attached. If a module is unavailable, consult the WSL kernel configuration and distribution support before proceeding. A systemd-enabled WSL distribution is assumed for the `systemctl` command.

## Attach a USB Bluetooth adapter

Install usbipd-win in an elevated Windows PowerShell, then reopen the shell:

```powershell
winget install --interactive --exact dorssel.usbipd-win
usbipd list
```

Identify the Bluetooth adapter and substitute its actual BUSID for `1-2` below. Do not select an unrelated USB device.

```powershell
usbipd bind --busid 1-2
usbipd attach --wsl --busid 1-2
usbipd list
```

Windows cannot use the same Bluetooth controller while it is attached to WSL. Consider a dedicated USB Bluetooth dongle if your keyboard or mouse relies on Bluetooth. Reattachment may be needed after WSL or Windows restarts.

Back in WSL:

```bash
lsusb
bluetoothctl list
bluetoothctl show
```

If no controller appears, check the kernel log (`sudo dmesg | grep -iE 'bluetooth|btusb|firmware' | tail -n 40`) and restart the Bluetooth service if appropriate.

## Pair the radio

Stop competing gateways. Put the TH-D75 into Bluetooth pairing mode and use `bluetoothctl` interactively:

```text
power on
pairable on
agent on
default-agent
scan on
```

Once the radio is discovered, replace the example MAC with its actual address:

```text
pair 00:11:22:33:44:55
trust 00:11:22:33:44:55
scan off
pairable off
quit
```

Confirm pairing with `bluetoothctl info 00:11:22:33:44:55`. The gateway opens its own RFCOMM connection; a permanently connected audio profile is not required. Set the radio to Bluetooth Reflector Terminal Mode and follow the main README's startup instructions. Use your own callsign, address and authorized host lists. The Windows browser can normally access a loopback-bound dashboard via `http://localhost:8765`.

To return the Bluetooth adapter to Windows, stop the gateway first, then run `usbipd detach --busid 1-2` in Windows PowerShell using the actual BUSID.

Reference: [Microsoft USB device connection guide](https://learn.microsoft.com/windows/wsl/connect-usb).
