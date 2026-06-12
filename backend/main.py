"""胖墩消消乐 — Windows 顽固软件强力卸载器入口。

职责：
1. 检测管理员权限，缺失则通过 UAC 重新以管理员身份启动自身。
2. 创建 pywebview 窗口，加载打包好的前端，并注入 JS API 桥。

开发模式：设置环境变量 AISP_DEV=1 时加载 Vite 开发服务器 (http://localhost:5273)。
"""
from __future__ import annotations

import ctypes
import os
import sys

import webview

from api import Api


def _is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False


def _relaunch_as_admin():
    """用 UAC 以管理员身份重启自身。返回 True 表示已发起重启、应退出当前进程。"""
    params = " ".join(f'"{a}"' for a in sys.argv[1:])
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, f'"{os.path.abspath(sys.argv[0])}" {params}', None, 1
        )
        # ShellExecuteW > 32 表示成功
        return rc > 32
    except Exception:
        return False


def _frontend_url():
    if os.environ.get("AISP_DEV") == "1":
        return "http://localhost:5273"

    # 打包后（PyInstaller）资源放在 sys._MEIPASS 下
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(base, "frontend_dist", "index.html"),
        os.path.join(base, "frontend", "dist", "index.html"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "dist", "index.html"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    # 兜底：返回第一个候选，pywebview 会报错提示
    return candidates[0]


def _finish_cleanup_headless():
    """重启后由 RunOnce 拉起：无界面地把上次没删干净的项再清一遍，然后退出。"""
    from core import pending
    from core.remover import Remover

    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    data_dir = os.path.join(base, "PangdunXiaoxiaole")
    os.makedirs(data_dir, exist_ok=True)
    log_file = os.path.join(data_dir, "uninstall.log")

    def log(msg):
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(str(msg) + "\n")
        except Exception:
            pass

    log("===== 重启后续删（RunOnce）开始 =====")
    remover = Remover(log=log, backups_dir=os.path.join(data_dir, "backups"), data_dir=data_dir)
    pending.run_pending(data_dir, remover, log=log)
    log("===== 重启后续删结束 =====")


def main():
    # 重启续删：RunOnce 以 --finish-cleanup 拉起时，无界面清理后退出。
    if "--finish-cleanup" in sys.argv[1:]:
        if not _is_admin() and _relaunch_as_admin():
            return
        _finish_cleanup_headless()
        return

    # 开发模式（AISP_DEV=1）不自动提权，避免联调时反复弹 UAC、丢失环境变量。
    dev = os.environ.get("AISP_DEV") == "1"
    if not dev and not _is_admin():
        if _relaunch_as_admin():
            return  # 已弹 UAC，由提权后的实例接管
        # 提权失败也继续运行（功能受限，删除可能失败）

    api = Api()
    window = webview.create_window(
        title="胖墩消消乐 · 强力卸载 / 空间清理 / 大文件发现",
        url=_frontend_url(),
        js_api=api,
        width=1040,
        height=720,
        min_size=(880, 600),
        background_color="#FFF8E7",
    )
    # 不再把 window 绑到 api（避免循环引用）；api 内部用 webview.windows[0] 取窗口。
    _ = window
    # debug=True 会让 pywebview 内省 WinForms 原生对象，触发递归报错噪音；
    # 仅在显式要求 DevTools 时开启。
    webview.start(debug=os.environ.get("AISP_DEVTOOLS") == "1")


if __name__ == "__main__":
    main()
