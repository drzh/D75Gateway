**简体中文** | [English](voice.en.md)

# 普通话及英文语音

D-STAR 使用预编码 AMBE，不直接播放 TTS MP3/WAV。自带美/英式英文及普通话男女四套；补缺不覆盖，选择缺失/无效语音时回退可用 bank。`--voice-dir` 可指定可选目录；Windows 默认用户目录 `audio`。`--allow-no-audio` 无播报也保留 Echo 和数字语音。TTS、FFmpeg、xombe-enc 仅生成资源时需要。

## 试听紧凑间隔

```bash
python3 -m d75gateway.voice_builder --sample-assembled \
  --voice zh-CN-XiaoxiaoNeural --rate=+5% --work-dir chinese_preview_v080_work
python3 -m d75gateway.voice_preview \
  --dstar chinese_preview_v080_work/preview.dstar --callsign N0CALL
```

产生组装示例而非完整 bank，第二条默认 dry run。停止 D75Gateway 和活动 D75Link 后，用自己的合法呼号、实际蓝牙地址追加 `--address 00:11:22:33:44:55 --play`；仅本地电台，不连接反射器，示例内容不表示真实已连接。

## 完整生成

```bash
python3 -m d75gateway.voice_builder --self-test
python3 -m d75gateway.voice_builder \
  --voice zh-CN-XiaoxiaoNeural --rate=+5% --name zh_CN_female \
  --favorite XLX002A --favorite REF030C \
  --work-dir chinese_female_v080_work --output-dir d75-voices
python3 -m d75gateway.voice_builder \
  --voice zh-CN-YunyangNeural --rate=+5% --name zh_CN_male \
  --favorite XLX002A --favorite REF030C \
  --work-dir chinese_male_v080_work --output-dir d75-voices
```

`--from-dstar DIRECTORY` 打包现有 TOKEN.dstar 九字节帧；`--help` 查看参数。停止、备份旧 bank，完整复制同一对 `.ambe/.indx` 到运行 `audio` 或 `--voice-dir`，重启选择男女声。

- `--edge-ms 30`：PCM token 两端约30 ms（10 ms RMS 检测，20 ms 对齐），相邻字符目标60–80 ms，实际依 TTS。
- `--phrase-tail-ms 120`：状态短语后约120 ms 再加下一 token 前沿。
- `--silence-db -50`：静音阈值 dBFS；辅音截断可用 -55 或更大边缘。
- `--rate=+5%`：默认语速，可单独改；`--no-trim` 保留静音；多次 `--favorite` 整编号优先片段。

只裁 PCM 外部静音，不动内部停顿和 20 ms D-STAR 节奏、原 0.8 s radio guard。新 work 目录避免旧缓存；网页试听使用当前真实连接状态及所选语音/模式，不保存、不切换、不发网络。合成测试仅证明格式、帧与索引，不证明实际声音或分发授权。
