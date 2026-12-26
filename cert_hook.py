import os
import sys
from pathlib import Path

bundle = Path(sys._MEIPASS) / "wan-certs" / "cacert.pem"
os.environ["SSL_CERT_FILE"] = str(bundle)
os.environ.pop("SSL_CERT_DIR", None)
