**简体中文** | [English](release-notes-v0.9.0.en.md)

# D75Gateway v0.9.0

## 更新

- Windows 启动器加入独立 Demo 按钮、演示场景选择；GUI/CLI 两个打包后 EXE 均需执行实际回环 HTTP 鉴权自检。兼容已有 Demo API v1。
- Linux 新增普通用户版本化安装、独立数据目录及可选 systemd 用户服务。默认不启动或启用服务，不支持或修改 Pi-Star。
- Tag 统一触发 Windows 和 Android 构建，校验 APK 应用 ID、版本、签名证书和校验和，再创建一个 Draft Release。可选固定证书校验；无固定密钥时只生成明确标注的 debug preview。
- 修正可选 mbelib-neo 2.2 接口适配器，提供本地 CMake 构建及 ABI 自检；不捆绑实际声码器库。

## 验收与限制

维护者报告 v0.8.9 全部验收通过。本轮恢复基线并开展新离线回归。Windows 实际 EXE、Android APK、真实解码、Pi 开机 systemd 和长时间实体通联仍须验收。公开发布前审查默认资源及依赖分发权。呼号查询、国家识别及持久化质量指标留待后续。

参阅 [Linux 部署](deployment.md)、[解码器](decoder.md)、[演示](demo.md) 与 [发布流程](release.md)。
