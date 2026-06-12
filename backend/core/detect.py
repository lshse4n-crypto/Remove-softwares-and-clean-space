"""通用安装路径 / 数据目录探测。

思路沿用 CorpLink 卸载脚本：
- 注册表 InstallLocation / UninstallString 所在目录
- 运行中进程的可执行文件路径
- Windows 服务的 ImagePath
- 常见数据目录（ProgramData / Roaming / LocalAppData）按名称匹配
不同的是这里要做到“通用”，因此对数据目录采用保守的名称匹配，避免误删。
"""
from __future__ import annotations

import os
import re

try:
    import psutil  # type: ignore
    _HAS_PSUTIL = True
except Exception:  # pragma: no cover
    psutil = None
    _HAS_PSUTIL = False


def _norm(path):
    if not path:
        return ""
    return os.path.normpath(path.strip().strip('"')).rstrip("\\")


def _exe_dir_from_uninstall(uninstall_string):
    """从 UninstallString 里提取卸载程序所在目录。"""
    if not uninstall_string:
        return ""
    s = uninstall_string.strip()
    m = re.match(r'^"([^"]+\.exe)"', s, re.IGNORECASE)
    if not m:
        m = re.match(r'^(\S+\.exe)', s, re.IGNORECASE)
    if not m:
        return ""
    exe = m.group(1)
    return os.path.dirname(exe)


def get_install_roots(app):
    """返回该程序的安装根目录候选（已存在的、去重）。"""
    roots = []

    def add(path):
        p = _norm(path)
        if p and os.path.isdir(p) and p not in roots:
            roots.append(p)

    add(app.get("install_location"))
    add(_exe_dir_from_uninstall(app.get("uninstall_string")))

    # 进程可执行文件如果落在已知根目录之下，不新增；
    # 但若安装目录未知，则用进程路径反推（仅当 install_location 为空时）。
    if not roots and _HAS_PSUTIL:
        name_token = _name_token(app.get("name", ""))
        for proc in psutil.process_iter(["name", "exe"]):
            try:
                exe = proc.info.get("exe") or ""
            except Exception:
                continue
            if not exe:
                continue
            low = exe.lower()
            if name_token and name_token in low:
                add(os.path.dirname(exe))

    return roots


def get_processes_under(roots):
    """返回可执行文件位于 roots 之下的进程 (pid, name, exe)。"""
    result = []
    if not roots or not _HAS_PSUTIL:
        return result
    norm_roots = [r.lower() + "\\" for r in roots]
    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            exe = (proc.info.get("exe") or "").lower()
        except Exception:
            continue
        if not exe:
            continue
        if any(exe.startswith(r) for r in norm_roots):
            result.append((proc.info["pid"], proc.info.get("name") or "", proc.info.get("exe") or ""))
    return result


def get_services_under(roots):
    """返回二进制路径位于 roots 之下的 Windows 服务名。"""
    services = []
    if not roots or not _HAS_PSUTIL:
        return services
    norm_roots = [r.lower() for r in roots]
    try:
        for svc in psutil.win_service_iter():
            try:
                info = svc.as_dict()
                bin_path = (info.get("binpath") or "").lower()
            except Exception:
                continue
            if not bin_path:
                continue
            # 去掉可能的引号与参数
            m = re.match(r'^"?([a-z]:\\[^"]+?\.exe)', bin_path)
            exe = m.group(1) if m else bin_path
            if any(exe.startswith(r) for r in norm_roots):
                services.append(info.get("name"))
    except Exception:
        pass
    return [s for s in services if s]


def _name_token(name):
    """从程序名提取一个用于匹配的小写无空格 token。"""
    token = re.sub(r"[^0-9a-zA-Z]", "", name or "").lower()
    return token


def get_data_dirs(app):
    """保守匹配残留数据目录（ProgramData / Roaming / Local）。

    仅当目录名与程序名或发行商高度吻合时才返回，避免误删共享目录。
    """
    candidates = []
    bases = [
        os.environ.get("ProgramData", r"C:\ProgramData"),
        os.environ.get("APPDATA", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    name = app.get("name", "")
    publisher = app.get("publisher", "")
    tokens = {t for t in (_name_token(name), _name_token(publisher)) if len(t) >= 4}
    if not tokens:
        return candidates

    for base in bases:
        if not base or not os.path.isdir(base):
            continue
        try:
            for entry in os.listdir(base):
                full = os.path.join(base, entry)
                if not os.path.isdir(full):
                    continue
                folder_token = _name_token(entry)
                if not folder_token:
                    continue
                # 完整包含关系才算命中（双向，较保守）
                if any(folder_token == t or (len(t) >= 5 and t in folder_token) for t in tokens):
                    candidates.append(_norm(full))
        except OSError:
            continue

    return candidates


def detect_all(app):
    """汇总探测结果，给 preview / uninstall 用。"""
    roots = get_install_roots(app)
    data_dirs = get_data_dirs(app)

    # 命中专项规则时，补上规则表里配置的固定数据目录（中文名/特殊命名无法被
    # get_data_dirs 的 token 匹配命中时的兜底，如飞连的 %ProgramData%\CorpLink）。
    from . import rules
    prof = rules.match_profile(app)
    if prof:
        for pd in rules.profile_data_dirs(prof):
            if pd not in data_dirs:
                data_dirs.append(pd)

    return {
        "install_roots": roots,
        "data_dirs": data_dirs,
        "processes": get_processes_under(roots),
        "services": get_services_under(roots),
        "has_psutil": _HAS_PSUTIL,
    }
