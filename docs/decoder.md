**简体中文** | [English](decoder.en.md)

# 本地 D-STAR 接收解码器

v0.9.0 已通过 Windows x64、WSL x64、Android ARM64 真实接收监听。v0.9.1 保持 mbelib-neo 2.2.0 ABI、蓝牙、无线调度与默认关闭监听。公开包不捆绑声码器。加载前确认本地库可信且有权使用，审查 [上游](https://github.com/arancormonk/mbelib-neo/tree/v2.2.0) 许可、专利和分发条件。

## 复用原有解码器

先停止 Gateway。Windows 启动器选择配置接收解码器，选择已批准的 `d75rx.dll`；也可用 CLI：

```powershell
python -m d75gateway --decoder check "$env:LOCALAPPDATA\D75Gateway\decoder\d75rx.dll"
python -m d75gateway --decoder set "$env:LOCALAPPDATA\D75Gateway\decoder\d75rx.dll"
```

```bash
python3 -m d75gateway --decoder check /absolute/path/to/libd75rx.so
python3 -m d75gateway --decoder set /absolute/path/to/libd75rx.so
python3 -m d75gateway --decoder status
```

`--data-dir` 指定实际运行目录，`--decoder clear` 仅清除保存的配置。`D75_RX_DECODER` 优先，如需使用持久化配置则清除环境变量及可选 systemd decoder.env 对应设置，重启进程。加载错误可见于日志和控件提示，不阻止网关运行。

## 本地一键构建

在源码根目录执行，使用已安装的编译工具和已批准的库：

```powershell
python -m scripts.setup_rx_decoder --approve-local --target windows --mbelib-prefix "$env:LOCALAPPDATA\D75Gateway\mbelib-neo"
```

```bash
python3 -m scripts.setup_rx_decoder --approve-local --target linux --mbelib-prefix "$HOME/.local/opt/mbelib-neo"
```

可以用 `--mbelib-source /path/to/mbelib-neo` 代替 `--mbelib-prefix` 构建已审查的 v2.2.0 源码。桌面端自检成功后才保存新路径，旧库不覆盖。Windows 需 VS2022 C++ 组件，Linux 需 C/C++ 与 CMake。不自动下载或安装声码器，不自动启动服务。

## Android 私有 APK

公开 Gradle 构建默认忽略旧 `jniLibs`。原有的两个 ARM64 SO 可直接复用，必须显式指定包含 `arm64-v8a/libd75rx.so` 和 `arm64-v8a/libmbe-neo.so` 的 JNI 根目录。在 android 目录执行：

```powershell
gradle "-Pd75LocalDecoderDir=C:\path\to\jniLibs" :app:assembleDebug
```

或从源码根目录自动构建和整理：

```powershell
python -m scripts.setup_rx_decoder --approve-local --target android --mbelib-prefix "$env:LOCALAPPDATA\D75Gateway\mbelib-neo-android-arm64"
```

加 `--build-apk --gradle C:\path\to\gradle.bat` 可生成私有 debug APK。可选 `--sdk`、`--ndk`、`--cmake`、`--java-home`、`--build-python`（Chaquopy 需 Python 3.13）。安装需同一签名，不要为了签名问题直接卸载应用。公开发布将拒绝包含可选声码器的 APK。不要提交或分发未经授权的库。

自检最多解码 250 帧，不播放、保存或发送语音。模拟库测试不代表真实解码，Android 架构与 APK 文件检查也不代表运行兼容性。完整参数和验收限制参见 [English](decoder.en.md)。
