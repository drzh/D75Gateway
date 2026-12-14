**简体中文** | [English](decoder.en.md)

# 可选 D-STAR 本地接收解码器

v0.9.0 的适配器针对 mbelib-neo 2.2.0 D-STAR API，修正旧接口调用。它不包含声码器实现，不会自动下载或安装解码库。请先审查 [上游](https://github.com/arancormonk/mbelib-neo/tree/v2.2.0) 的授权、专利和分发条件；仅使用可信且允许使用的本地库。真实编译与音质需要实测，模拟 ABI 测试不代表真实解码通过。

安装获准的 mbelib-neo 2.2.x（含 CMake package），然后在源码根目录运行：

```bash
cmake -S scripts/rx_decoder -B build/rx-decoder -DCMAKE_PREFIX_PATH=/path/to/approved/mbelib-install
cmake --build build/rx-decoder --config Release
python -m scripts.check_rx_decoder /absolute/path/to/libd75rx.so
```

Windows 用实际生成的 `d75rx.dll` 路径，确保依赖 DLL 可被加载，PowerShell 启动网关前设置：

```powershell
$env:D75_RX_DECODER = 'C:\path\to\d75rx.dll'
.\D75Gateway.exe
```

Linux 用 `export D75_RX_DECODER=/absolute/path/to/libd75rx.so`；用户 systemd 服务可在 `~/.config/d75gateway/decoder.env` 写入 `D75_RX_DECODER=/absolute/path/to/libd75rx.so` 并重启服务。Android 需要针对 ARM64 NDK 交叉构建获准库和依赖，放入 `android/app/src/main/jniLibs/arm64-v8a/` 后本地构建。不要提交或公开未经授权的库。

自检读取最多 250 个 AMBE 帧，核对返回的 160 个 8 kHz 小端 PCM 样本，打印峰值及平均解码时间；不播放、不保存、不发送语音。应另外用真实接收验证音质和延迟。缺少库时网关保持可用，监听不可用；解码器出错应停止本地监听。播放默认关闭，不影响原有 TX、蓝牙和 20 ms 调度。Demo 使用测试音而非真实 AMBE 解码。
