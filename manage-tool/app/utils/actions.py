"""调用 huahua-gbrain-database 的 gbrain-ctl（唯一运维后端）。"""
import os
import shutil
import subprocess

NODE = r"C:\Program Files\nodejs\node.exe"
CTL = r"E:\huahua-gbrain-database\tools\gbrain-ctl.mjs"


def ctl(*args, timeout=120):
    """返回 (ok, output)。"""
    exe = NODE if os.path.exists(NODE) else (shutil.which("node") or "node")
    try:
        r = subprocess.run([exe, CTL, *args], capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        return r.returncode == 0, out
    except subprocess.TimeoutExpired:
        return False, f"command timed out after {timeout}s"
    except Exception as e:
        return False, str(e)
