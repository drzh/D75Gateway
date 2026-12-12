**简体中文** | [English](CONTRIBUTING.en.md)

# 参与开发

1. 创建独立功能分支：`git switch -c feature/name`。
2. 只修改有关模块，避免将协议、UI 和格式化混在同一提交。
3. 在相关 `d75gateway/selftests/` 或 `tests/` 中增加回归测试，运行 `python3 -m tests.run_offline` 及对应 JavaScript 测试。
4. 对传输、计时或音频变化，使用实际 TH-D75 验证；Windows 还须运行原生构建工作流。
5. 同时更新中文与英文 `CHANGELOG`、相关文档及发布说明，保留双向语言链接；保持 CLI 和 JSON 兼容，若迁移则明确说明。运行 `python scripts/check_docs.py`。
6. 提交前检查 `git diff`，避免泄露呼号、蓝牙标识符、令牌、抓包和私有数据。

不得提交 D75Link 二进制、真实电台抓包、用户配置、历史库和未经许可的第三方 AMBE；维护者明确提供的默认资源例外，但分发权仍需核实。项目尚未选定统一许可证。
