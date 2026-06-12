"""macOS 飞连 / CorpLink 专项清理规则。

公开资料显示 macOS 版常见卡点：
- 官方残留清理脚本位于 /usr/local/corplink/uninstall.*
- /Applications/CorpLink.app 可能带 schg/uchg 文件锁，需要 chflags 解锁
- LaunchAgent/LaunchDaemon 需要先 bootout 再删除
"""
from __future__ import annotations

import glob
import os
import plistlib
import shutil
import subprocess

PREVIEW_LIMIT = 80

APP_PATHS = [
    "/Applications/CorpLink.app",
    "/Applications/飞连.app",
    "/Applications/Feilian.app",
]

UNINSTALLERS = [
    "/usr/local/corplink/uninstall.s",
    "/usr/local/corplink/uninstall.sh",
    "/usr/local/corplink/uninstall",
]

PROCESS_KEYWORDS = ["corplink", "CorpLink", "feilian", "Feilian", "volcengine"]

PLIST_PATTERNS = [
    "~/Library/LaunchAgents/*corplink*.plist",
    "~/Library/LaunchAgents/*feilian*.plist",
    "/Library/LaunchAgents/*corplink*.plist",
    "/Library/LaunchAgents/*feilian*.plist",
    "/Library/LaunchDaemons/*corplink*.plist",
    "/Library/LaunchDaemons/*feilian*.plist",
    "/Library/LaunchDaemons/*volcengine*.plist",
]

DATA_PATTERNS = [
    "/usr/local/corplink",
    "~/Library/Logs/CorpLink",
    "~/Library/Application Support/*CorpLink*",
    "~/Library/Application Support/*corplink*",
    "~/Library/Application Support/*Feilian*",
    "~/Library/Caches/*CorpLink*",
    "~/Library/Caches/*corplink*",
    "~/Library/Caches/*Feilian*",
    "~/Library/Preferences/*corplink*.plist",
    "~/Library/Preferences/*CorpLink*.plist",
    "~/Library/Preferences/*feilian*.plist",
    "/Library/Application Support/*CorpLink*",
    "/Library/Application Support/*corplink*",
    "/Library/PrivilegedHelperTools/*corplink*",
    "/Library/PrivilegedHelperTools/*CorpLink*",
    "/Library/PrivilegedHelperTools/*feilian*",
]

PROTECTED_ROOTS = {
    "/",
    "/System",
    "/bin",
    "/sbin",
    "/usr",
    "/private",
    "/Library",
    "/Applications",
    os.path.expanduser("~"),
    os.path.expanduser("~/Library"),
}


def _norm(path):
    return os.path.normpath(os.path.expanduser(path or "")).rstrip("/")


def _exists(path):
    return os.path.exists(_norm(path))


def _glob_many(patterns):
    items = []
    for pattern in patterns:
        items.extend(glob.glob(os.path.expanduser(pattern)))
    return list(dict.fromkeys(_norm(p) for p in items if p))


def _is_safe_delete(path):
    p = _norm(path)
    if not p or p in PROTECTED_ROOTS:
        return False
    if os.path.islink(p):
        return False
    for root in PROTECTED_ROOTS:
        if root != "/" and root.startswith(p + "/"):
            return False
    return (
        p.startswith("/Applications/")
        or p.startswith("/usr/local/corplink")
        or p.startswith("/Library/LaunchAgents/")
        or p.startswith("/Library/LaunchDaemons/")
        or p.startswith("/Library/Application Support/")
        or p.startswith("/Library/PrivilegedHelperTools/")
        or p.startswith(os.path.expanduser("~/Library/"))
    )


def _run(args, timeout=60):
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"
    except Exception as exc:
        return -2, str(exc)


def _plist_label(path):
    try:
        with open(path, "rb") as f:
            data = plistlib.load(f)
        return data.get("Label") or os.path.splitext(os.path.basename(path))[0]
    except Exception:
        return os.path.splitext(os.path.basename(path))[0]


def _running_processes():
    code, out = _run(["/bin/ps", "-axo", "pid=,comm="], timeout=20)
    result = []
    if code != 0:
        return result
    for line in out.splitlines():
        raw = line.strip()
        if not raw:
            continue
        parts = raw.split(None, 1)
        if len(parts) != 2:
            continue
        pid, cmd = parts
        low = cmd.lower()
        if any(k.lower() in low for k in PROCESS_KEYWORDS):
            try:
                pid_int = int(pid)
            except ValueError:
                continue
            result.append({"pid": pid_int, "name": os.path.basename(cmd), "exe": cmd})
    return result


def _app_info(path):
    info_plist = os.path.join(path, "Contents", "Info.plist")
    bundle_id = ""
    version = ""
    try:
        with open(info_plist, "rb") as f:
            data = plistlib.load(f)
        bundle_id = data.get("CFBundleIdentifier") or ""
        version = data.get("CFBundleShortVersionString") or data.get("CFBundleVersion") or ""
    except Exception:
        pass
    return bundle_id, version


def scan_apps():
    """返回可展示在现有程序列表里的 macOS 飞连专项项。"""
    apps = []
    app_paths = [p for p in APP_PATHS if _exists(p)]
    data_hits = _glob_many(DATA_PATTERNS + PLIST_PATTERNS)
    if not app_paths and not data_hits:
        return apps
    app_path = app_paths[0] if app_paths else "/Applications/CorpLink.app"
    bundle_id, version = _app_info(app_path) if os.path.isdir(app_path) else ("", "")
    apps.append({
        "id": "MACOS|corplink",
        "name": "飞连 / CorpLink（macOS 专项）",
        "publisher": "Volcengine CorpLink",
        "version": version,
        "install_location": app_path,
        "uninstall_string": next((p for p in UNINSTALLERS if _exists(p)), ""),
        "quiet_uninstall_string": "",
        "icon": "",
        "estimated_size_kb": 0,
        "reg_path": bundle_id,
    })
    return apps


def preview():
    app_paths = [_norm(p) for p in APP_PATHS if _exists(p)]
    uninstallers = [_norm(p) for p in UNINSTALLERS if _exists(p)]
    plist_paths = _glob_many(PLIST_PATTERNS)
    data_dirs = _glob_many(DATA_PATTERNS)
    all_delete = list(dict.fromkeys(app_paths + plist_paths + data_dirs))
    safe = [p for p in all_delete if _is_safe_delete(p)]
    blocked = [p for p in all_delete if p not in safe]
    return {
        "name": "飞连 / CorpLink（macOS 专项）",
        "has_official": bool(uninstallers),
        "official_uninstallers": uninstallers,
        "install_roots": app_paths,
        "data_dirs": data_dirs,
        "processes": _running_processes(),
        "services": [_plist_label(p) for p in plist_paths],
        "launch_plists": plist_paths,
        "reg_path": "macOS 无注册表；请留意 VPN/描述文件需手动移除",
        "will_delete": safe[:PREVIEW_LIMIT],
        "blocked": blocked[:PREVIEW_LIMIT],
        "manual_checks": [
            "系统设置 -> VPN：移除 CorpLink/飞连相关 VPN 配置",
            "系统设置 -> 隐私与安全性 -> 描述文件：检查企业/飞连相关描述文件",
            "终端执行：systemextensionsctl list，检查 CorpLink/Volcengine 相关扩展",
        ],
        "has_psutil": True,
    }


def _bootout_plist(path, log):
    p = _norm(path)
    if not os.path.exists(p):
        return
    if p.startswith(os.path.expanduser("~/Library/LaunchAgents/")):
        target = f"gui/{os.getuid()}"
        args = ["/bin/launchctl", "bootout", target, p]
    elif p.startswith("/Library/LaunchDaemons/"):
        args = ["/bin/launchctl", "bootout", "system", p]
    else:
        args = ["/bin/launchctl", "bootout", p]
    code, out = _run(args, timeout=30)
    log(f"launchctl bootout {p}: code={code} {out.strip()}")


def _unlock(path, log):
    p = _norm(path)
    if not os.path.exists(p):
        return
    for flag in ("noschg", "nouchg"):
        code, out = _run(["/usr/bin/chflags", "-R", flag, p], timeout=60)
        log(f"chflags {flag} {p}: code={code} {out.strip()}")


def _delete_path(path, log):
    p = _norm(path)
    if not _is_safe_delete(p) or not os.path.exists(p):
        return False
    _unlock(p, log)
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p)
    else:
        os.remove(p)
    return True


def uninstall(log=None, try_official=True):
    log = log or (lambda *_: None)
    prev = preview()
    summary = {"name": prev["name"], "deleted": [], "blocked": prev["blocked"], "failed": [], "manual_checks": prev["manual_checks"]}

    if try_official and prev["official_uninstallers"]:
        script = prev["official_uninstallers"][0]
        log(f"调用飞连官方卸载脚本: {script}")
        code, out = _run(["/bin/bash", script], timeout=180)
        log(f"官方卸载脚本结束 code={code} {out.strip()}")

    for proc in prev["processes"]:
        pid = str(proc.get("pid"))
        log(f"结束飞连进程 pid={pid} {proc.get('name')}")
        _run(["/bin/kill", "-9", pid], timeout=10)

    for plist in prev["launch_plists"]:
        _bootout_plist(plist, log)

    # 重新预览一次，避免官方卸载脚本已经清掉部分路径。
    current = preview()
    for path in current["will_delete"]:
        try:
            if _delete_path(path, log):
                summary["deleted"].append(path)
                log(f"已删除: {path}")
        except Exception as exc:
            summary["failed"].append({"path": path, "error": str(exc)})
            log(f"[失败] 删除 {path}: {exc}")

    if summary["manual_checks"]:
        log("提示：VPN/描述文件/System Extension 可能需要到系统设置手动移除。")
    return summary


def is_corplink_app(app):
    return str(app.get("id") or "") == "MACOS|corplink"
