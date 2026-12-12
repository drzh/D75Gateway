[简体中文](voice.md) | **English**

# Mandarin voice banks

D-STAR requires pre-encoded AMBE frames; it cannot directly play TTS MP3 or WAV files. v0.8.1 includes the maintainer-supplied US and UK English and Mandarin female and male AMBE banks. Missing pairs are seeded automatically; existing voice packs are retained. Alternate banks can be imported from an authorized source. The gateway reads project-local `d75gateway/resources/audio/` by default, with `--voice-dir` as an optional override. It falls back to an installed bank if the selected optional bank is unavailable or invalid. Native Windows defaults to `%LOCALAPPDATA%\D75Gateway\audio`; with `--allow-no-audio`, no installed bank means spoken status is unavailable but Echo and digital voice remain usable. TTS and an AMBE encoder are not needed during gateway operation.

Generate voice assets on a development computer with Edge TTS, FFmpeg and `xombe-enc` installed. The owner successfully auditioned the earlier Mandarin male and female banks on a real TH-D75. The v0.8 compact timing changes should be auditioned on your own radio; RC2 does not change the encoder or voice assembly.

## Audition compact token spacing

Start with an assembled sample using individual `linked XLX 0 0 2 A` tokens rather than a single TTS sentence. This is useful for checking gaps before generating all 44 base tokens.

```bash
python3 -m d75gateway.voice_builder --sample-assembled \
  --voice zh-CN-XiaoxiaoNeural --rate=+5% --work-dir chinese_preview_v080_work
```

This creates `chinese_preview_v080_work/preview.dstar` (not a complete voice bank). From the repository root, inspect it with a dry run:

```bash
python3 -m d75gateway.voice_preview \
  --dstar chinese_preview_v080_work/preview.dstar --callsign N0CALL
```

Stop the running D75Gateway and any active D75Link service before radio playback. Use your own callsign and Bluetooth MAC address, and append `--address 00:11:22:33:44:55 --play` to the dry-run command. Restore other services only when needed. The preview tool never opens a reflector connection; its example message does not indicate a real link.

## Generate complete voice banks

Once satisfied with the sample, use separate work directories for the female and male voices:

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

`--from-dstar DIRECTORY` can package existing `TOKEN.dstar` raw nine-byte frames. Run `python3 -m d75gateway.voice_builder --help` for the full options.

Stop the gateway and back up the existing voice banks. Copy both `.ambe` and `.indx` files for each voice into `d75gateway/resources/audio/` (or the explicitly configured `--voice-dir`). Restart and select Mandarin female or male in the dashboard.

## Compact timing options

- `--edge-ms 30`: retain approximately 30 ms around each token in PCM (10 ms RMS detection, aligned to 20 ms boundaries). Adjacent letter/digit gaps target roughly 60–80 ms; actual results depend on TTS and encoding.
- `--phrase-tail-ms 120`: retain approximately 120 ms after a status phrase such as linked/linking, plus the next token's leading guard.
- `--silence-db -50`: RMS silence threshold in dBFS. If consonants are clipped, try a lower threshold (such as -55) or larger edge guard.
- `--rate=+5%`: default speaking rate. You can use `--rate=-5%` and adjust trimming independently.
- `--no-trim`: retain original outer silence. Repeat `--favorite` to generate whole identifier clips; these take priority over individual-token assembly when available.

Only outer PCM silence is trimmed, not internal pauses. D-STAR 20 ms frame pacing and the existing 0.8-second radio guards remain unchanged. Use a new work directory to avoid reusing old manifest caches. Generate into a separate directory, back up existing banks, stop the gateway, replace matching `.ambe`/`.indx` pairs, then restart. The dashboard preview plays the current actual link state using the selected, possibly unsaved, voice and mode; it does not save settings, change the link or transmit network audio.

The offline tests validate synthetic PCM, simulated encoder output, frame lengths, packaging and indexing; they do not establish real speech quality. Verify asset usage and redistribution permissions independently.
