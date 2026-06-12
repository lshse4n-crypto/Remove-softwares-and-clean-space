"""误删防护：受保护路径黑名单 + 注册表备份。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime

# 创建子进程时隐藏窗口
_NO_WINDOW = 0x08000000


def _norm(path):
    if not path:
        return ""
    return os.path.normpath(path.strip().strip('"')).rstrip("\\")


def _expand(path):
    return _norm(os.path.expandvars(path))


def _protected_set():
    """构造受保护路径集合（小写）。这些目录及其“祖先”禁止删除。"""
    items = [
        r"%SystemRoot%",
        r"%SystemRoot%\System32",
        r"%SystemRoot%\SysWOW64",
        r"%ProgramFiles%",
        r"%ProgramFiles(x86)%",
        r"%ProgramData%",
        r"%ProgramData%\Microsoft",
        r"%PUBLIC%",
        r"%APPDATA%",
        r"%APPDATA%\Microsoft",
        r"%LOCALAPPDATA%",
        r"%LOCALAPPDATA%\Microsoft",
        r"%USERPROFILE%",
        os.environ.get("SystemDrive", "C:") + "\\",
    ]
    result = set()
    for it in items:
        p = _expand(it)
        if p:
            result.add(p.lower())
    return result


_PROTECTED = _protected_set()


def is_protected(path):
    """判断该路径是否禁止删除。

    规则：
    - 空路径 / 非法 → 受保护
    - 盘根（如 C:\\）→ 受保护
    - 命中黑名单本身 → 受保护
    - 该路径是任一受保护目录的“祖先”（删它会带走系统目录）→ 受保护
    - 路径层级太浅（盘符下不足两层）→ 受保护
    """
    p = _norm(path)
    if not p:
        return True

    low = p.lower()

    # 盘根：如 "c:" 或 "c:\"
    if len(p) <= 3 and p[1:2] == ":":
        return True

    if low in _PROTECTED:
        return True

    # 是受保护目录的祖先
    for prot in _PROTECTED:
        if prot.startswith(low + "\\"):
            return True

    # 层级过浅：盘符 + 仅一层（如 C:\Foo）一般是安装根，允许；
    # 但 C:\ 已在上面拦截。这里再挡掉只有盘符没有子目录的情况。
    parts = [seg for seg in p.split("\\") if seg]
    if len(parts) < 2:  # 例如 ["C:"]
        return True

    return False


def filter_safe(paths):
    """把路径分成 (safe, blocked)。"""
    safe, blocked = [], []
    for p in paths:
        (blocked if is_protected(p) else safe).append(_norm(p))
    # 去重保序
    safe = list(dict.fromkeys(safe))
    blocked = list(dict.fromkeys(blocked))
    return safe, blocked


def registry_exists(reg_path):
    """用 reg query 判断注册表键是否存在。"""
    if not reg_path:
        return False
    try:
        proc = subprocess.run(
            ["reg", "query", reg_path],
            capture_output=True, text=True, creationflags=_NO_WINDOW,
        )
        return proc.returncode == 0
    except Exception:
        return False


def backup_registry(reg_path, backups_dir, log=None):
    """用 reg.exe 导出注册表分支到 backups_dir，返回备份文件路径或 None。"""
    if not reg_path:
        return None
    # 键不存在属正常情况（如 64 位机没有 WOW6432Node 那份），静默跳过，避免吓人。
    if not registry_exists(reg_path):
        return None
    os.makedirs(backups_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = reg_path.replace("\\", "_").replace(":", "")
    out_file = os.path.join(backups_dir, f"{safe_name}_{stamp}.reg")
    try:
        proc = subprocess.run(
            ["reg", "export", reg_path, out_file, "/y"],
            capture_output=True, text=True, creationflags=_NO_WINDOW,
        )
        if proc.returncode == 0 and os.path.exists(out_file):
            if log:
                log(f"已备份注册表: {out_file}")
            return out_file
        if log:
            log(f"备份注册表失败({reg_path}): {proc.stderr.strip()}")
    except Exception as exc:  # pragma: no cover
        if log:
            log(f"备份注册表异常({reg_path}): {exc}")
    return None
