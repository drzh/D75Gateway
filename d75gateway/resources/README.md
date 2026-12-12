**简体中文** | [English](README.en.md)

# 内置及本地运行资源

`defaults/audio/`、`defaults/hosts/` 是维护者提供的只读初始资源；`defaults/hosts/upstream/` 原样保留基线。相邻 `audio/`、`hosts/` 是可写运行副本并由 Git 忽略；Windows 使用用户目录。

`python3 -m d75gateway.resource_setup --install-defaults` 安装缺失默认，`--check` 验证。正常启动也自动补缺，不覆盖现有语音对和 Hosts。禁止提交历史、凭证、抓包、生成工作文件和可变 Hosts。见 [运行资源](../../docs/resources.md) 与 [授权声明](../../NOTICE.md)。
