---
name: ios-appstore-preflight
description: iOS / SwiftUI App Store 提审防拒审静态体检 Skill（纯 Python 零依赖）。50ms 扫描 Xcode 项目源码与 Info.plist / PrivacyInfo.xcprivacy，提前拦截 Apple 审核指南 2.1 / 3.1.1 / 4.3 / 5.1.1 的 12 类高频拒审陷阱（隐私清单缺失、权限描述缺失、ATS 放宽、StoreKit 缺恢复购买、登录缺注销账号、硬编码测试地址/密钥等）。
---

# iOS App Store 提审防拒审体检（ios-appstore-preflight）

独立开发者和外包团队最怕的不是写不出功能，而是传上 App Store Connect 等了 48 小时，收到一封 **Guideline 2.1 / 3.1.1 / 5.1.1** 拒审邮件。

本 Skill 使用纯 Python 零依赖静态扫描 Xcode 项目目录（`.swift` / `.m` / `Info.plist` / `PrivacyInfo.xcprivacy` / `.pbxproj`），在打包上传 TestFlight / App Store 前 50ms 拦截 12 类最高频拒审雷区。

## 12 类高频拒审检测规则

1. **`IOS_PRIVACY_MANIFEST_MISSING` [ERROR]**：项目调用了 Apple 强制声明的 Required Reason API（`UserDefaults`、`fileModificationDate`、`systemUptime`、`statfs`、`activeInputModes`），但工程内未检测到 `PrivacyInfo.xcprivacy` 隐私清单（Guideline 5.1.1 / ITMS-91053）。
2. **`IOS_MISSING_USAGE_DESCRIPTION` [ERROR]**：代码中调用了相机（`AVCaptureDevice`）、相册（`PHPhotoLibrary`）、定位（`CLLocationManager`）、麦克风（`AVAudioSession`）或推送/追踪（`ATTrackingManager`），但 `Info.plist` 缺少对应的 `NS*UsageDescription` 权限说明文案。
3. **`IOS_ATS_ARBITRARY_LOADS` [WARN]**：`Info.plist` 开启了 `NSAllowsArbitraryLoads = true`，易触发安全审核追问。
4. **`IOS_MISSING_EXPORT_COMPLIANCE` [INFO]**：`Info.plist` 缺少 `ITSAppUsesNonExemptEncryption`，每次上传 TestFlight 都需手动点合规问卷。
5. **`IOS_IAP_MISSING_RESTORE` [ERROR]**：项目引入了 `StoreKit` / 内购（`Product.products` / `SKPaymentQueue`），但全文未发现「恢复购买」调用（`AppStore.sync()` / `restoreCompletedTransactions`），高概率触发 **Guideline 3.1.1** 拒审。
6. **`IOS_AUTH_MISSING_DELETE_ACCOUNT` [ERROR]**：项目实现了用户注册/登录（`ASAuthorizationAppleIDProvider` / `SignInWithApple` / `signUp`），但全文未检测到账号注销/删除入口（`deleteAccount` / `注销账号`），高概率触发 **Guideline 5.1.1(v)** 拒审。
7. **`IOS_THIRD_PARTY_LOGIN_NO_APPLE` [WARN]**：检测到微信/Google/手机号第三方登录，但未检测到 `Sign in with Apple`（Guideline 4.8）。
8. **`IOS_HARDCODED_LOCALHOST_URL` [ERROR]**：源码中残留 `http://localhost`、`http://127.0.0.1`、`http://192.168.` 测试地址，触发 **Guideline 2.1**（审核环境白屏/断网）。
9. **`IOS_HARDCODED_SECRET_KEY` [ERROR]**：源码中检测到疑似硬编码 API Key（`sk-`、`AIza`、`ghp_` 等明文密钥）。
10. **`IOS_PLACEHOLDER_TEXT` [WARN]**：UI 文案中残留 `Lorem ipsum`、`TODO:`、`FIXME:`、`测试账号` 等占位符（Guideline 2.1 App Completeness）。
11. **`IOS_FORCE_UNWRAP_DENSITY` [INFO]**：高频 `!` 强制解包提示，防审核员冷启动闪退（Guideline 2.1）。
12. **`IOS_PRIVATE_API_RISK` [ERROR]**：检测到疑似私有 API 调用（`UIApplication.shared.suspend`、`perform(Selector(("_` 等），触发 **Guideline 2.5.1** 拒审。

## 快速使用

```bash
# 扫描整个 iOS / Xcode 工程目录（Markdown 报告）
python3 scripts/ios_preflight.py /path/to/MyiOSApp --format md

# 接入 CI / Xcode Build Phase（JSON 输出，命中 ERROR 返回退出码 2）
python3 scripts/ios_preflight.py /path/to/MyiOSApp --format json
```

## 更多工具与深度服务
- 多 Agent 工程质量门禁：`https://github.com/Tomsabay/dialectic-agent-kit`
- 架构与交付诊断：`https://stylefuse.top/agent-audit/`
