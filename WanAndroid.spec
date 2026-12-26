"""Build a single Windows EXE with the native Qt WebView2 plugin."""
from pathlib import Path
import sys
import certifi
import PySide6

qt = Path(PySide6.__file__).parent
plugin = qt / "plugins" / "webview" / "qtwebview_webview2.dll"
data = [("assets", "assets"), ("style.qss", "."), (certifi.where(), "wan-certs")]
# Some managed Python distributions include a TLS exclusion list.
exclusions = Path(sys.base_prefix) / "Lib" / "codex-rejected-cas.pem"
if exclusions.exists():
    data.append((str(exclusions), "."))
a = Analysis(
    ["main.py"], datas=data,
    binaries=[(str(plugin), "PySide6/plugins/webview")],
    runtime_hooks=["cert_hook.py"],
    excludes=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="WanAndroid",
          icon="assets/app.ico", console=False, upx=False)
