**简体中文** | [English](resources.en.md)

# 运行资源

`d75gateway/resources/defaults/` 内置维护者提供的四套 `en_US`、`en_GB`、`zh_CN_female`、`zh_CN_male` 的 `.ambe/.indx`，三张 Hosts (`dplus.txt`, `dextra.txt`, `dcs.txt`) 与三张 `hosts/upstream/` 原始参考表，14 文件逐字节保留。快照支持 3,010 个唯一十进制名称（755 REF、755 XRF、752 DCS、748 XLX）；其他字母数字条目保留但当前电台语法不选择。部分记录指向私有 IPv4 或已过时；不保证可达。七处活动/上游差异保留，不含锁、刷新元数据、旧备份。

默认资源复制至 `DATA_DIR/audio/`、`DATA_DIR/hosts/`，Linux 源码默认 `d75gateway/resources/`，Windows `%LOCALAPPDATA%\D75Gateway`。只补缺不覆盖；不完整的语音配对须手工修复，禁止不同版本混合。显式 `--audio-dir`/`--hosts-dir` 不自动种入。只读安装选可写 `--data-dir`。

```bash
python3 -m d75gateway.resource_setup --install-defaults
python3 -m d75gateway.resource_setup --check
python3 -m d75gateway --callsign N0CALL --self-test
```

无参数也安装默认；`--init-dirs` 只创建空目录；`--check` 不修改文件。正常启动包括 offline 自动补缺，已知目标无需首轮下载。在线刷新作用于运行副本。

迁移先停止旧网关，将旧 `audio/`、`hosts/` 含 `.local.txt`、`.upstream/` 复制到新可写目录后种入。支持 `--hosts-from DIR`、`--audio-from DIR`、`--voices-from DIR`、授权 `--download-missing`、独立 `--voice-dir`。校验文件格式与 token 覆盖，不证明 DNS、声音质量或分发权。每文件原子发布而非整组事务；中断导入后手工检查配对。

私有运行数据、生成文件、抓包、令牌及历史禁止提交，备份请私下保存。默认资源公开授权尚未独立验证，见 [授权声明](../NOTICE.md) 与 [Hosts](hosts.md)。
