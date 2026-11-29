# ios-appstore-preflight

[![CI](https://github.com/Tomsabay/ios-appstore-preflight/actions/workflows/ci.yml/badge.svg)](https://github.com/Tomsabay/ios-appstore-preflight/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](scripts/ios_preflight.py)


```bash
# Install as an Agent Skill (Claude Code / Codex / Cursor / Antigravity / OpenClaw)
npx skills add Tomsabay/ios-appstore-preflight
```
**Zero-dependency 50ms static App Store review preflight auditor & Agent Skill (`SKILL.md`) for Xcode / SwiftUI projects — catches the 12 most common Apple Review Guideline 2.1 / 2.5.1 / 3.1.1 / 4.8 / 5.1.1 rejection triggers before you upload to TestFlight or App Store Connect.**

专为 iOS / SwiftUI 独立开发者与外包团队打造的零依赖提审防拒审体检工具（兼容 Xcode Build Phase / CI / Claude Code / Cursor）。

> **Zero-Install 50ms Online Auditor & 1v1 Rejection Rescue (EN / 中文)**: <https://stylefuse.top/ios-preflight/>

---

## 12 App Store Rejection Traps Caught Before Upload

| Rule Code | Guideline | What It Catches |
|---|---|---|
| `IOS_PRIVACY_MANIFEST_MISSING` | `5.1.1 / ITMS-91053` | Uses `UserDefaults`/`@AppStorage`/`systemUptime`/`statfs` without `PrivacyInfo.xcprivacy` |
| `IOS_MISSING_USAGE_DESCRIPTION` | `5.1.1` | Uses Camera / Photos / Location / Mic / ATT without matching `NS*UsageDescription` in `Info.plist` |
| `IOS_IAP_MISSING_RESTORE` | `3.1.1` | Imports `StoreKit` / `Product.products` without `AppStore.sync()` / `restoreCompletedTransactions` |
| `IOS_AUTH_MISSING_DELETE_ACCOUNT` | `5.1.1(v)` | Has user login/registration without an in-app Account Deletion flow |
| `IOS_THIRD_PARTY_LOGIN_NO_APPLE` | `4.8` | Offers Google/WeChat/FB login without Sign in with Apple |
| `IOS_HARDCODED_LOCALHOST_URL` | `2.1` | Leftover `http://localhost` / `127.0.0.1` / `192.168.x.x` URLs |
| `IOS_HARDCODED_SECRET_KEY` | `1.6` | Hardcoded API keys (`sk-`, `AIza`, `ghp_`) in Swift/Obj-C source |
| `IOS_PRIVATE_API_RISK` | `2.5.1` | Private selector invocations (`_suspend`, `NSSelectorFromString("_...")`) |
| `IOS_ATS_ARBITRARY_LOADS` | `ATS` | `NSAllowsArbitraryLoads = true` in `Info.plist` |
| `IOS_PLACEHOLDER_TEXT` | `2.1` | Leftover `Lorem ipsum` / release-blocking TODOs |
| `IOS_MISSING_EXPORT_COMPLIANCE` | `TestFlight` | Missing `ITSAppUsesNonExemptEncryption` in `Info.plist` |

---

## Quick Start

```bash
git clone https://github.com/Tomsabay/ios-appstore-preflight.git
cd ios-appstore-preflight

# Audit an Xcode project (Markdown report)
python3 scripts/ios_preflight.py /path/to/MyiOSApp --format md

# CI / Fastlane / Xcode Build Phase gate (JSON; exits 2 on ERROR)
python3 scripts/ios_preflight.py /path/to/MyiOSApp --format json
```

## Related Open-Source Tools & Services
- **[dialectic-agent-kit](https://github.com/Tomsabay/dialectic-agent-kit)** — Deterministic guardrails for multi-agent debugging & code review
- **[quant-backtest-guard](https://github.com/Tomsabay/quant-backtest-guard)** — 10-rule AST look-ahead bias linter for quant backtests
- **[abaqus_agent](https://github.com/Tomsabay/abaqus_agent)** — Autonomous FEA workbench & MCP server for Abaqus
- **Architecture Audit & Custom Delivery**: <https://stylefuse.top/agent-audit/>
