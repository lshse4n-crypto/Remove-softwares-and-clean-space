"""枚举 Windows 已安装程序（读卸载注册表）。

数据来源（三处 Uninstall 注册表）：
- HKLM 64 位
- HKLM 32 位（WOW6432Node）
- HKCU

另：若飞连等已删掉「卸载信息」注册表但 Program Files 里仍有文件夹，
会追加一条「残留」虚拟项，避免列表里再也扫不出来。
"""
from __future__ import annotations

import hashlib
import os
import string

if os.name == "nt":
    import winreg
else:  # macOS/Linux 没有注册表；scan_installed 会返回平台专项项。
    winreg = None

_SUB_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
_SUB_PATH_WOW = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"

# (hive, 逻辑子路径, winreg 访问标志, reg.exe 用的根名, reg.exe 物理路径)
_SOURCES = []
if winreg is not None:
    _SOURCES = [
        (winreg.HKEY_LOCAL_MACHINE, _SUB_PATH, winreg.KEY_WOW64_64KEY, "HKLM", _SUB_PATH),
        (winreg.HKEY_LOCAL_MACHINE, _SUB_PATH, winreg.KEY_WOW64_32KEY, "HKLM", _SUB_PATH_WOW),
        (winreg.HKEY_CURRENT_USER, _SUB_PATH, 0, "HKCU", _SUB_PATH),
    ]


def _read(key, name):
    try:
        value, _ = winreg.QueryValueEx(key, name)
        return value
    except OSError:
        return None


def _read_int(key, name):
    value = _read(key, name)
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _iter_corplink_program_dirs():
    """常见飞连安装目录（各盘符）。"""
    for letter in string.ascii_uppercase:
        drive = f"{letter}:\\"
        if not os.path.isdir(drive):
            continue
        for rel in (r"Program Files\CorpLink", r"Program Files (x86)\CorpLink"):
            p = os.path.normpath(os.path.join(drive, rel))
            if os.path.isdir(p):
                yield p


def _merge_corplink_residuals(apps):
    """磁盘上仍有 CorpLink 目录，但注册表已无卸载项时，补一条可再次强删的条目。"""
    existing = set()
    for a in apps.values():
        il = (a.get("install_location") or "").strip().rstrip("\\").lower()
        if il:
            existing.add(il)
        # 名称里带飞连且已有安装路径也算已覆盖
        nm = (a.get("name") or "").lower()
        if "飞连" in nm or "corplink" in nm:
            if il:
                existing.add(il)

    for root in _iter_corplink_program_dirs():
        low = root.lower()
        if low in existing:
            continue
        # 若已有条目安装路径是其子目录或父目录，视为已覆盖
        skip = False
        for ep in existing:
            if not ep:
                continue
            if low == ep or low.startswith(ep + "\\") or ep.startswith(low + "\\"):
                skip = True
                break
        if skip:
            continue
        rid = "RESIDUAL|CorpLink|" + hashlib.md5(root.encode("utf-8")).hexdigest()[:12]
        apps[rid] = {
            "id": rid,
            "name": "飞连（残留：文件夹仍在，控制面板项可能已消失）",
            "publisher": "Volcengine CorpLink",
            "version": "",
            "install_location": root,
            "uninstall_string": "",
            "quiet_uninstall_string": "",
            "icon": "",
            "estimated_size_kb": 0,
            "reg_path": "",  # 无卸载注册表项，不删 HKLM\...\Uninstall\...
        }


def scan_installed():
    """返回已安装程序列表（list[dict]），按名称排序、去重。"""
    if winreg is None:
        try:
            from . import macos_corplink
            return macos_corplink.scan_apps()
        except Exception:
            return []

    apps = {}

    for hive, sub_path, wow_flag, reg_root, reg_phys in _SOURCES:
        access = winreg.KEY_READ | wow_flag
        try:
            root = winreg.OpenKey(hive, sub_path, 0, access)
        except OSError:
            continue

        with root:
            index = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1

                try:
                    sub_key = winreg.OpenKey(root, sub_name, 0, access)
                except OSError:
                    continue

                with sub_key:
                    display_name = _read(sub_key, "DisplayName")
                    if not display_name:
                        continue
                    # 跳过系统组件与更新补丁
                    if _read_int(sub_key, "SystemComponent") == 1:
                        continue
                    if _read(sub_key, "ParentKeyName"):
                        continue
                    release_type = _read(sub_key, "ReleaseType")
                    if release_type in ("Security Update", "Update Rollup", "Hotfix"):
                        continue

                    app_id = f"{reg_root}|{wow_flag}|{sub_name}"
                    apps[app_id] = {
                        "id": app_id,
                        "name": display_name,
                        "publisher": _read(sub_key, "Publisher") or "",
                        "version": _read(sub_key, "DisplayVersion") or "",
                        "install_location": (_read(sub_key, "InstallLocation") or "").strip().strip('"'),
                        "uninstall_string": _read(sub_key, "UninstallString") or "",
                        "quiet_uninstall_string": _read(sub_key, "QuietUninstallString") or "",
                        "icon": _read(sub_key, "DisplayIcon") or "",
                        "estimated_size_kb": _read_int(sub_key, "EstimatedSize") or 0,
                        # reg.exe 物理完整路径，用于备份/删除
                        "reg_path": f"{reg_root}\\{reg_phys}\\{sub_name}",
                    }

    _merge_corplink_residuals(apps)
    return sorted(apps.values(), key=lambda a: a["name"].lower())
