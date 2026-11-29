import importlib.util
import plistlib
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "ios_preflight.py"
spec = importlib.util.spec_from_file_location("ios_preflight", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


def test_dirty_ios_project_catches_all_traps():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        plist = {
            "NSAppTransportSecurity": {"NSAllowsArbitraryLoads": True},
        }
        with (root / "Info.plist").open("wb") as f:
            plistlib.dump(plist, f)
        (root / "App.swift").write_text(
            """
import SwiftUI
import StoreKit
import AVFoundation

struct MainView: View {
    @AppStorage("seen") var seen = false
    let api = "http://127.0.0.1:8080/api"
    let key = "sk-1234567890abcdefghijklmnop"
    let note = "Lorem ipsum placeholder"
    func start() {
        _ = AVCaptureDevice.default(for: .video)
        _ = WXApi.sendAuthReq()
        _ = createUser()
        _ = Product.products(for: ["pro"])
        UIApplication.shared.perform(Selector(("_suspend")))
    }
}
""",
            encoding="utf-8",
        )
        rep = mod.audit_ios_project(root)
        codes = {f["code"] for f in rep["findings"]}
        assert rep["score"] < 20
        for expected in (
            "IOS_PRIVACY_MANIFEST_MISSING",
            "IOS_MISSING_USAGE_DESCRIPTION",
            "IOS_ATS_ARBITRARY_LOADS",
            "IOS_MISSING_EXPORT_COMPLIANCE",
            "IOS_IAP_MISSING_RESTORE",
            "IOS_AUTH_MISSING_DELETE_ACCOUNT",
            "IOS_THIRD_PARTY_LOGIN_NO_APPLE",
            "IOS_HARDCODED_LOCALHOST_URL",
            "IOS_HARDCODED_SECRET_KEY",
            "IOS_PLACEHOLDER_TEXT",
            "IOS_PRIVATE_API_RISK",
        ):
            assert expected in codes, f"missing {expected} in {codes}"


def test_clean_ios_project_passes():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        plist = {
            "NSCameraUsageDescription": "用于扫描文档与拍摄头像",
            "ITSAppUsesNonExemptEncryption": False,
        }
        with (root / "Info.plist").open("wb") as f:
            plistlib.dump(plist, f)
        (root / "PrivacyInfo.xcprivacy").write_text("<plist version=\"1.0\"><dict/></plist>", encoding="utf-8")
        (root / "App.swift").write_text(
            """
import SwiftUI
import StoreKit
import AuthenticationServices

struct CleanApp: View {
    @AppStorage("theme") var theme = "dark"
    let api = "https://api.example.com/v1"
    func restore() async throws { try await AppStore.sync() }
    func deleteAccount() async {}
    func signInWithApple() { _ = ASAuthorizationAppleIDProvider() }
}
""",
            encoding="utf-8",
        )
        rep = mod.audit_ios_project(root)
        assert rep["score"] == 100 and rep["findings"] == [], rep


if __name__ == "__main__":
    test_dirty_ios_project_catches_all_traps()
    test_clean_ios_project_passes()
    print("IOS_PREFLIGHT_ALL_TESTS_PASS=1")
