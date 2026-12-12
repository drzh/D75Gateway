**简体中文** | [English](history.en.md)

# 通联历史与隐私

网络模式默认保存已接受且结束的 RX/TX 流及反射器连接事件到 `DATA_DIR/history.sqlite3`。一行代表一段传输，不等于双向 QSO。仅本地元数据，不存 AMBE、慢数据或音频；不查询外部呼号服务。

```bash
# 追加到网络运行命令
--history-days 30
--history-days 0
--history-file /path/to/private/history.sqlite3
--no-history
```

默认90天，0无限保留；禁用不删除旧文件。维护前停止网关备份 SQLite；数据库含呼号、目标、时间，私下保存。失败时继续网关，记录可能丢弃并报告。实时循环仅有界内存队列，SQLite 写入、清理、查询和导出独立线程；历史查询只读。区分正常、超时、中断、断链等结束原因。

Dashboard 支持 Last Heard、呼号、目标、方向及日期筛选、分页、最近连接、1/7/30天统计、CSV/JSON 下载（上限10,000匹配行）。历史关闭或不可用显示相应状态。导出需鉴权，仍仅可信访问。

| HTTP API | 结果 |
|---|---|
| `GET /api/history` | 行记录，limit 1–200（默认50）、offset、has_more |
| `GET /api/history/last-heard` | 每呼号最近 RX |
| `GET /api/history/links` | 连接事件 |
| `GET /api/history/stats` | 1/7/30天 RX/TX、计数、时长及帧 |
| `GET /api/history/recent` | 近期成功连接及可选收藏统计 |
| `GET /api/history/export?format=csv` | CSV、json 或 adi 附件 |

## ADIF

RX ADIF 使用 UTC、MODE=DIGITALVOICE、SUBMODE=DSTAR、SWL 标记；仅接收观察，不推断对方完成 QSO、频率、波段或 RST。TX-only ADIF 拒绝（未知对方）；全方向导出 ADIF 自动限 RX。CSV/JSON 继续包括 RX/TX 元数据。导入正式日志前检查，不提交合成记录或把接收观察当已确认 QSO。完整字段及过滤约定见英文版。
