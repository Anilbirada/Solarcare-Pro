from pathlib import Path
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn


def _get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


if __name__ == "__main__":
    lan_ip = _get_lan_ip()
    print("=" * 64)
    print("  SolarCare Pro — Full-Stack Server Starting")
    print(f"  Laptop Browser : http://127.0.0.1:8000")
    print(f"  Android / WiFi : http://{lan_ip}:8000")
    print(f"  Download APK   : http://{lan_ip}:8000/downloads/SolarCarePro.apk")
    print(f"  API Docs       : http://127.0.0.1:8000/docs")
    print("=" * 64)
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
