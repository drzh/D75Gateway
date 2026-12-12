**简体中文** | [English](hosts.en.md)

# Hosts 管理

默认 HTTPS 来源顺序（提供 `DPlus_Hosts.txt`、`DExtra_Hosts.txt`、`DCS_Hosts.txt`）：

1. `https://www.pistar.uk/downloads/`
2. `https://hosts.pa7lim.nl/hosts/bluedv/`（[公开来源说明](https://www.pa7lim.nl/dstar-hosts-files/)）

请求标识为 D75Gateway，403、无效内容或可疑缩水则尝试下一个来源；不保证可达。不冒充客户端、不绕过访问控制；可用已授权本地副本或重复 `--hosts-source HTTPS_BASE` 配置授权来源。重定向仍需 HTTPS；基础 URL 不允许凭证或 query。仅影响地址解析，不改变协议/模块。

## 初始化与刷新

自带三张活动表和上游基线，仅补齐缺失的内部表；已有用户文件优先。若部分本地目录可用且包含 CLI 目标，立即启动，后台刷新；若无可用目录/目标且表缺失，则尝试同步 bootstrap；失败请导入合法本地文件或在部分可用目录中省略目标。缺失下载不覆盖有效文件。

```bash
python3 -m d75gateway.resource_setup --install-defaults
python3 -m d75gateway.resource_setup --download-missing
python3 -m d75gateway.resource_setup --check
```

内部 `DATA_DIR/hosts` 默认每24小时更新；`--hosts-update-hours 0` 禁用周期更新但仍可手动与必要的启动下载；`--hosts-offline` 禁止所有在线刷新。显式 `--hosts-dir` 默认外部只读策略，需设置 1–720 小时才允许更新。只读 Pi-Star 采用可写数据目录。

Web Refresh hosts 在已认证后提交一个后台任务，全部下载验证通过才应用快照；当前连接不重连，删除的活动/期望项可能暂时保留，直到重新加载。显示前缀统计、来源、成功时间、错误及 `.refresh.json` 元数据。Web 设置当前间隔不跨重启；周期失败最多一小时后重试（启用周期时）。

停止网关后可维护：

```bash
python3 -m d75gateway.host_update --missing-only
python3 -m d75gateway.host_update
```

## 自定义覆盖与备份

原 `dplus.local.txt`、`dextra.local.txt`、`dcs.local.txt` 可手工写入真实授权地址，例如 `XLX002 your-verified-host.example` 仅为示例。刷新/重启应用；同名 XLX 默认 DCS 优先或由 `--xlx-protocol` 决定。首次无 `.upstream/` 时保守保留全部原差异（可能含过时地址），以后与基线比较。移除旧覆盖需从 `.local.txt` 和合并表删除；`.previous/` 保存上一次表，原注释保留于备份，规范化表保留识别到的字母数字和元数据，但电台仍使用十进制三位编号。修改前完整备份含隐藏目录，停止时恢复。

Web 新增覆盖文件 `hosts/overrides.json`（最多 500 条），以六字符名为键、值 `protocol` 与 `address`。REF/DPlus、XRF/DExtra、DCS/DCS、XLX/DCS 或 DExtra，端口固定。接受已验证 IPv4/DNS 名；导入合并、导出仅显式覆盖。删除覆盖露出底层表与旧 local 覆盖，并非删除上游。运行中经后台更新任务，应用目录才完成；停止时 HTTP worker 保存并重载。即使在线刷新关闭也可编辑。当前连接端点保持至重连。

网络/无效/空/过大/严重缩水列表拒绝发布。更新锁防并发；每文件原子写入，不是多文件事务，存储失败可留下部分磁盘变化，但运行中保持旧目录。Hosts 记录不是连通性或在线模块保证。原始默认资源不修改。见 [资源](resources.md)。
