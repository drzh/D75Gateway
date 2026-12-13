**简体中文** | [English](release.en.md)

# 自动发布流程

确认离线测试和主分支 CI 通过；`pyproject.toml` 与 `d75gateway/__init__.py` 必须和稳定标签一致。

```bash
git push origin main
git tag -a v0.8.9 -m "Release D75Gateway v0.8.9"
git push origin v0.8.9
```

Native Windows executable 工作流执行 Windows 回归、两 EXE 构建和 smoke test，上传 artifact。Release job 检查 tag、Linux/JS 回归、双语文档及 Windows 校验和，构建 wheel、源码并准备草稿：

- `D75Gateway-Windows-x64.zip`（GUI/CLI、双语指南及许可通知）
- `D75Gateway-v0.8.9-source.zip`
- `d75gateway-0.8.9-py3-none-any.whl`
- `SHA256SUMS.txt`

发布说明中文在前、英文在后。使用 repo scoped GITHUB_TOKEN，仅 release job 有 contents:write。手动 dispatch 只构建 artifact；不匹配 tag 失败，已发布 Release 不覆盖，可重跑刷新草稿。管理员可能需允许 Actions 创建发布。

审核草稿、Windows 实体和电台回归、依赖通知及默认 AMBE/Hosts 分发权，确认后手动 Publish。EXE 未代码签名。Android Beta 独立 workflow（沿用 Android Preview APK 名称） 输出 可选固定签名或 debug 签名 APK artifact；本版尚待构建和实测，默认不自动上传到公开 Release。详见 [Android](android.md)。
