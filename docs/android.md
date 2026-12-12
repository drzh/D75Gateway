**简体中文** | [English](android.en.md)

# Android Beta 与后续路线

v0.8.8 延续 Android 10+（API 29）ARM64、Kotlin/Chaquopy、Python 3.13、应用 ID `org.d75gateway.preview`。维护者已报告 v0.8.7（含两项 Android hotfix）全部测试通过；本版新增原生 Service 和文件选择器源码，开发环境没有 Android SDK，尚未构建 v0.8.8 APK 或验证锁屏、文件选择等实体行为。

## 构建与安装

1. 推送源码后进入 [GitHub Actions](https://github.com/drzh/D75Gateway/actions)，选择 **Android Preview APK → Run workflow → main**，也可通过 `v0.8.8` tag 触发。成功后下载 `D75Gateway-Android-arm64-preview`，解压取得 APK（沿用原 workflow/artifact 名称）。APK 不自动上传公开 Release。
2. Linux 构建机安装 JDK 17、Gradle 8.10.2、Android SDK platform 35/build-tools 35.0.0、Python 3.13。运行 `bash scripts/build_android.sh`；AGP 8.8.2、Kotlin 2.0.21、Chaquopy 17.2.0 不变。输出 `dist/D75Gateway-Android-arm64-preview.apk`。
3. debug 签名仅用于测试，签名不同可能无法覆盖安装。先导出重要数据；卸载会删除私有目录。正式稳定签名后续实现，不提交密钥。

## 使用与后台运行

- 系统蓝牙配对 TH-D75，电台进入 Bluetooth Reflector Terminal Mode / DV Gateway，断开其他网关。启动 App，点击打开控制面板，授予附近设备权限。Android 13+ 可授权通知以访问打开面板/停止服务操作。
- App 从可见 Activity 启动 `connectedDevice` 前台服务，服务持有唯一的共享管理进程及回环监听。填写合法呼号、选择已配对设备、先保持 TX 关闭。保存后在网页显式启动网关。没有开机自启或进程被杀后的自动重启。
- 锁屏、切换其他 App、文件选择器和 Activity 重建不主动停止服务。通知栏可重新打开面板，或执行“停止”；网页 Stop 只停止电台工作线程，App 的“退出服务”才关闭管理服务、蓝牙和 CPU 唤醒锁。服务活动期间保持 partial wake lock，可能增加电池消耗；不绕过 Doze、厂商省电/网络限制。系统强行停止 App 仍可终止通联。
- 重开面板使用新的一次性票据，旧票据不能重复使用；只有 `127.0.0.1` 随机端口允许网页请求，无公开监听。私有 `files/gateway/` 保留兼容配置格式。

## 文件操作

从设置、收藏、Hosts 页面导入 JSON 时，Android 调用系统文档选择器，仍执行原有 JSON 大小和格式验证。配置导入保持 TX 禁用。导出配置、收藏、Hosts、诊断、CSV/JSON/ADIF 历史时，选择保存位置；不自动上传文件。导出限预定义文件名及单次 4 MiB，历史过大时缩小筛选范围。取消不写数据；失败显示提示。不需要广泛存储权限，不提供任意路径读写接口。文件选择器原生行为需实机验收。

## 实现及限制

`AndroidRadioTransport`、公开 BluetoothSocket SPP UUID `00001101-0000-1000-8000-00805F9B34FB`、有界队列（32×4096 字节）、10 秒连接轮询、500 ms 写超时、20 ms 语音节奏不变。保留 v0.8.7 的硬链接权限回退及 CI SDK 查找修复。SPP 的广泛机型兼容性仍需验证。

`GatewayService` 独占管理应用的生命周期。`MainActivity` 绑定服务，仅在可见时轮询服务状态；关闭界面不等于停止。新的 `DashboardSession` 在服务退出前失效。导出使用定向于当前回环 origin 的 WebMessagePort；不注册全局 JavaScript 原生接口。Android SDK/Gradle 构建、通知权限、Doze、锁屏及系统文件选择器须按 [测试](testing.md) 完成真机验收。

| 版本 | 验收目标 |
|---|---|
| v0.8.7 Preview | 维护者已报告通过测试 |
| v0.8.8 Beta | 稳定布局、connectedDevice 服务与文件操作；新 APK 及锁屏验收 |
| v0.8.9 RC | 网络切换、自动重连、电池与长期稳定性、固定签名 |
| v0.9.0 | 硬件验收后 Windows/Linux/Android 正式支持、Linux 安装器/systemd |

参考 [Chaquopy](https://chaquo.com/chaquopy/doc/current/android.html)、[Android 前台服务类型](https://developer.android.com/develop/background-work/services/fgs/service-types)。发布前审查 [授权声明](../NOTICE.md)。
