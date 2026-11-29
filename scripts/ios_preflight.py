#!/usr/bin/env python3
"""Zero-dependency static App Store preflight auditor for iOS / SwiftUI Xcode projects."""
from __future__ import annotations

import argparse
import json
import plistlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class Finding:
    code: str
    guideline: str
    severity: str  # ERROR, WARN, INFO
    file: str
    line: int
    message: str
    fix_hint: str


IGNORE_DIRS = {".git", ".build", "Pods", "Carthage", "DerivedData", "node_modules", ".swiftpm", "build"}

USAGE_CHECKS = [
    ("NSCameraUsageDescription", r"\bAVCaptureDevice\b|\bUIImagePickerController\.SourceType\.camera\b", "相机"),
    ("NSPhotoLibraryUsageDescription", r"\bPHPhotoLibrary\b|\bUIImagePickerController\b", "相册"),
    ("NSLocationWhenInUseUsageDescription", r"\bCLLocationManager\b|\brequestWhenInUseAuthorization\b", "定位"),
    ("NSMicrophoneUsageDescription", r"\bAVAudioRecorder\b|\brequestRecordPermission\b", "麦克风"),
    ("NSUserTrackingUsageDescription", r"\bATTrackingManager\b|\brequestTrackingAuthorization\b", "IDFA 广告追踪"),
]

REQUIRED_REASON_APIS = [
    ("UserDefaults", r"\bUserDefaults\b|@AppStorage\b"),
    ("FileTimestamp", r"\bfileModificationDate\b|\bcreationDateKey\b|\bcontentModificationDateKey\b"),
    ("DiskSpace", r"\bvolumeAvailableCapacityKey\b|\bstatfs\b"),
    ("SystemBootTime", r"\bsystemUptime\b|\bmach_absolute_time\b"),
]


def _iter_files(root: Path) -> List[Path]:
    if root.is_file():
        return [root]
    out: List[Path] = []
    for p in sorted(root.rglob("*")):
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        if p.is_file():
            out.append(p)
    return out


def _read_plist(path: Path) -> Dict[str, Any]:
    try:
        with path.open("rb") as f:
            data = plistlib.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def audit_ios_project(root: Path) -> Dict[str, Any]:
    files = _iter_files(root)
    findings: List[Finding] = []

    source_files = [f for f in files if f.suffix.lower() in {".swift", ".m", ".mm", ".h"}]
    plist_files = [f for f in files if f.name == "Info.plist" or f.suffix.lower() == ".plist"]
    privacy_manifests = [f for f in files if f.name == "PrivacyInfo.xcprivacy"]

    merged_plist: Dict[str, Any] = {}
    info_plist_path = "Info.plist"
    for pf in plist_files:
        if pf.name == "Info.plist":
            info_plist_path = str(pf.relative_to(root)) if root.is_dir() else pf.name
            merged_plist.update(_read_plist(pf))

    combined_src_chunks: List[str] = []
    used_required_apis: Set[str] = set()
    used_permissions: Dict[str, Tuple[str, str, int]] = {}
    has_storekit = False
    has_restore = False
    has_auth = False
    has_delete_account = False
    has_third_party_login = False
    has_apple_login = False

    for sf in source_files:
        rel = str(sf.relative_to(root)) if root.is_dir() else sf.name
        text = sf.read_text(encoding="utf-8", errors="replace")
        combined_src_chunks.append(text)
        lines = text.splitlines()

        for api_name, pat in REQUIRED_REASON_APIS:
            if re.search(pat, text):
                used_required_apis.add(api_name)

        for key, pat, zh in USAGE_CHECKS:
            if key not in used_permissions:
                m = re.search(pat, text)
                if m:
                    ln = text[: m.start()].count("\n") + 1
                    used_permissions[key] = (zh, rel, ln)

        if re.search(r"\bimport\s+StoreKit\b|\bSKPaymentQueue\b|\bProduct\.products\b", text):
            has_storekit = True
        if re.search(r"AppStore\.sync\s*\(|restoreCompletedTransactions|恢复购买|Restore Purchases", text, re.I):
            has_restore = True

        if re.search(r"SignInWithApple|ASAuthorizationAppleIDProvider|signInWith|createUser|registerAccount|用户注册", text, re.I):
            has_auth = True
        if re.search(r"deleteAccount|removeAccount|注销账号|删除账号|Delete Account", text, re.I):
            has_delete_account = True
        if re.search(r"GIDSignIn|WXApi\.sendAuthReq|WeChatLogin|GoogleSignIn|FBSDKLogin", text, re.I):
            has_third_party_login = True
        if re.search(r"ASAuthorizationAppleIDProvider|SignInWithAppleButton|AuthenticationServices", text):
            has_apple_login = True

        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if re.search(r"https?://(?:localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(?::\d+)?", line, re.I):
                findings.append(
                    Finding(
                        "IOS_HARDCODED_LOCALHOST_URL",
                        "2.1 App Completeness",
                        "ERROR",
                        rel,
                        idx,
                        "源码中残留局域网 / localhost 调试地址，审核员真机运行将直接断网失败。",
                        "改用正式 HTTPS 生产域名，并通过 #if DEBUG 隔离本地联调地址。",
                    )
                )
            if re.search(r"['\"](?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,})['\"]", line):
                findings.append(
                    Finding(
                        "IOS_HARDCODED_SECRET_KEY",
                        "1.6 / Security",
                        "ERROR",
                        rel,
                        idx,
                        "检测到疑似明文硬编码第三方 API 密钥，打包 IPA 可被秒级反编译盗刷。",
                        "将密钥迁至后端代理转发，切勿硬编码进客户端二进制。",
                    )
                )
            if re.search(r"Lorem\s+ipsum|TODO:\s*before\s*release|FIXME:\s*crash", line, re.I):
                findings.append(
                    Finding(
                        "IOS_PLACEHOLDER_TEXT",
                        "2.1 App Completeness",
                        "WARN",
                        rel,
                        idx,
                        "源码中残留占位文案或未清理发布前 TODO，易触发 2.1 不完整拒审。",
                        "替换为正式产品文案并清理占位符。",
                    )
                )
            if re.search(r"UIApplication\.shared\.perform\(Selector\(\(?\"_?suspend", line) or re.search(r"NSSelectorFromString\(\"_", line):
                findings.append(
                    Finding(
                        "IOS_PRIVATE_API_RISK",
                        "2.5.1 Software Requirements",
                        "ERROR",
                        rel,
                        idx,
                        "检测到疑似调用下划线私有 API / Selector，可能直接触发 2.5.1 拒审。",
                        "改用 Apple 公开 SDK 接口。",
                    )
                )

    # PrivacyInfo.xcprivacy check
    if used_required_apis and not privacy_manifests:
        findings.append(
            Finding(
                "IOS_PRIVACY_MANIFEST_MISSING",
                "5.1.1 / ITMS-91053",
                "ERROR",
                info_plist_path,
                1,
                f"代码调用了 Apple 强制声明的 Required Reason API（{', '.join(sorted(used_required_apis))}），但工程未找到 `PrivacyInfo.xcprivacy`。",
                "在主 Target 添加 `PrivacyInfo.xcprivacy` 并声明对应 `NSPrivacyAccessedAPITypes`（如 UserDefaults -> CA92.1）。",
            )
        )

    # Info.plist permission usage descriptions
    if merged_plist or (root.is_dir() and used_permissions):
        for key, (zh, rel, ln) in used_permissions.items():
            val = str(merged_plist.get(key, "")).strip()
            if not val:
                findings.append(
                    Finding(
                        "IOS_MISSING_USAGE_DESCRIPTION",
                        "5.1.1 Data Collection",
                        "ERROR",
                        info_plist_path,
                        ln,
                        f"`{rel}:{ln}` 使用了{zh}能力，但 `Info.plist` 缺少 `{key}` 权限用途说明。",
                        f"在 Info.plist 添加 `{key}`，写明具体业务场景（如「用于拍摄照片生成模型」），切勿只写「用于访问{zh}」。",
                    )
                )
        ats = merged_plist.get("NSAppTransportSecurity")
        if isinstance(ats, dict) and ats.get("NSAllowsArbitraryLoads") is True:
            findings.append(
                Finding(
                    "IOS_ATS_ARBITRARY_LOADS",
                    "ATS Security",
                    "WARN",
                    info_plist_path,
                    1,
                    "`Info.plist` 全局开启了 `NSAllowsArbitraryLoads = true`（允许明文 HTTP），可能被审核追问安全理由。",
                    "全站切 HTTPS 并移除 `NSAllowsArbitraryLoads`，仅在必须时针对单个域名配置例外。",
                )
            )
        if merged_plist and "ITSAppUsesNonExemptEncryption" not in merged_plist:
            findings.append(
                Finding(
                    "IOS_MISSING_EXPORT_COMPLIANCE",
                    "TestFlight Efficiency",
                    "INFO",
                    info_plist_path,
                    1,
                    "`Info.plist` 未声明 `ITSAppUsesNonExemptEncryption`，每次传 TestFlight 需手动填出口合规。",
                    "若仅使用标准 HTTPS/TLS，添加 `<key>ITSAppUsesNonExemptEncryption</key><false/>`。",
                )
            )

    # StoreKit restore purchases
    if has_storekit and not has_restore:
        findings.append(
            Finding(
                "IOS_IAP_MISSING_RESTORE",
                "3.1.1 In-App Purchase",
                "ERROR",
                "StoreKit",
                1,
                "项目集成了 StoreKit 内购，但未检测到「恢复购买」调用（`AppStore.sync()` / `restoreCompletedTransactions`）。",
                "在付费页/设置页放置可见的「恢复购买」按钮并调用 `try await AppStore.sync()`（StoreKit 2）。",
            )
        )

    # Account deletion check
    if has_auth and not has_delete_account:
        findings.append(
            Finding(
                "IOS_AUTH_MISSING_DELETE_ACCOUNT",
                "5.1.1(v) Account Deletion",
                "ERROR",
                "Auth",
                1,
                "检测到账号登录/注册流程，但未发现「注销/删除账号」入口，极易触发 5.1.1(v) 拒审。",
                "在设置/个人中心增加清晰的「删除账号」按钮，确保真正删除服务端与本地账号数据。",
            )
        )

    # Sign in with Apple parity
    if has_third_party_login and not has_apple_login:
        findings.append(
            Finding(
                "IOS_THIRD_PARTY_LOGIN_NO_APPLE",
                "4.8 Login Services",
                "WARN",
                "Auth",
                1,
                "检测到第三方社交登录（微信/Google 等），但未检测到 `Sign in with Apple`。",
                "接入 `AuthenticationServices` 提供等权重 Sign in with Apple 登录入口。",
            )
        )

    score = 100
    for f in findings:
        score -= 20 if f.severity == "ERROR" else (8 if f.severity == "WARN" else 2)
    return {
        "project": str(root),
        "source_files_scanned": len(source_files),
        "score": max(0, score),
        "error_count": sum(1 for f in findings if f.severity == "ERROR"),
        "warn_count": sum(1 for f in findings if f.severity == "WARN"),
        "findings": [asdict(f) for f in findings],
    }


def render_md(rep: Dict[str, Any]) -> str:
    lines = [
        "# iOS App Store 提审防拒审体检报告 (ios-appstore-preflight)",
        f"- **扫描源码数**: `{rep['source_files_scanned']}`",
        f"- **过审健康分**: `{rep['score']}/100`（ERROR: `{rep['error_count']}` / WARN: `{rep['warn_count']}`）",
        "",
    ]
    if not rep["findings"]:
        lines.append("✅ 未发现常见 App Store 拒审高危项，可放心归档上传 TestFlight / App Store Connect。")
    else:
        for f in rep["findings"]:
            lines.append(f"### [{f['severity']}] `{f['code']}` ({f['guideline']}) — `{f['file']}:{f['line']}`")
            lines.append(f"- **风险**: {f['message']}")
            lines.append(f"- **修复**: {f['fix_hint']}")
            lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Zero-dependency iOS App Store preflight auditor")
    ap.add_argument("project_dir", type=Path, help="Path to Xcode project directory")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args(argv)
    rep = audit_ios_project(args.project_dir)
    if args.format == "json":
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(render_md(rep))
    return 2 if int(rep["error_count"]) > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
