"""大文件发现：按指定范围扫描 Top N 大文件并按类型归类。"""
from __future__ import annotations

import ctypes
import heapq
import mimetypes
import os
import stat
from datetime import datetime

from . import safety

DEFAULT_MIN_SIZE = 100 * 1024 * 1024
DEFAULT_TOP_N = 100
MAX_TOP_N = 500
PREVIEW_LIMIT = 200

EXCLUDED_DIR_NAMES = {
    "$recycle.bin",
    "system volume information",
    "windows",
    "winsxs",
    "system32",
    "syswow64",
    "program files",
    "program files (x86)",
    "programdata\\microsoft",
    ".git",
    ".svn",
    ".hg",
    "node_modules",
}

TYPE_MAP = {
    "视频": {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm", ".m4v", ".ts", ".mpeg", ".mpg"},
    "图片": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic", ".raw", ".psd"},
    "音频": {".mp3", ".flac", ".wav", ".aac", ".m4a", ".ogg", ".wma", ".ape"},
    "压缩包": {".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".tgz"},
    "安装包": {".exe", ".msi", ".msix", ".appx", ".dmg", ".pkg"},
    "文档": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".md", ".csv"},
    "日志": {".log", ".trace", ".etl"},
    "开发产物": {".pdb", ".obj", ".ilk", ".dll", ".lib", ".class", ".jar", ".war", ".map"},
    "镜像/虚拟磁盘": {".iso", ".img", ".vhd", ".vhdx", ".vmdk", ".qcow2", ".wim", ".esd"},
}


def _norm(path):
    return safety._norm(os.path.expandvars(path or ""))


def _is_reparse(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _is_excluded_dir(path):
    low = _norm(path).lower()
    if not low:
        return True
    parts = [p.lower() for p in low.split("\\") if p]
    name = parts[-1] if parts else low
    if name in EXCLUDED_DIR_NAMES:
        return True
    joined_tail = "\\".join(parts[-2:])
    return joined_tail in EXCLUDED_DIR_NAMES


def _is_drive_root(path):
    p = _norm(path)
    return len(p) <= 3 and p[1:2] == ":"


def _default_roots():
    home = os.path.expanduser("~")
    roots = [
        ("home", "用户目录", home),
        ("desktop", "桌面", os.path.join(home, "Desktop")),
        ("downloads", "下载", os.path.join(home, "Downloads")),
        ("documents", "文档", os.path.join(home, "Documents")),
        ("pictures", "图片", os.path.join(home, "Pictures")),
        ("videos", "视频", os.path.join(home, "Videos")),
    ]
    result = []
    for key, label, path in roots:
        p = _norm(path)
        if p and os.path.isdir(p):
            result.append({"key": key, "label": label, "path": p})
    return result


def scan_roots():
    """给前端展示的常用扫描范围。"""
    roots = _default_roots()
    drives = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = f"{letter}:\\"
        if os.path.isdir(root):
            drives.append({"key": f"drive-{letter.lower()}", "label": f"{letter}: 盘", "path": root})
    return {"common": roots, "drives": drives}


def _resolve_roots(options):
    options = options or {}
    raw_roots = options.get("roots") or []
    if not raw_roots:
        raw_roots = ["downloads"]
    common = {item["key"]: item["path"] for item in _default_roots()}
    for drive in scan_roots()["drives"]:
        common[drive["key"]] = drive["path"]
    roots = []
    blocked = []
    for item in raw_roots:
        path = common.get(item, item)
        p = _norm(path)
        if not p or not os.path.isdir(p):
            blocked.append({"path": path, "reason": "路径不存在或不是目录"})
            continue
        if (safety.is_protected(p) and not _is_drive_root(p)) or _is_reparse(p) or _is_excluded_dir(p):
            blocked.append({"path": p, "reason": "受保护或不建议扫描的目录"})
            continue
        roots.append(p)
    return list(dict.fromkeys(roots)), blocked


def _type_by_magic(path):
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return ""
    if head.startswith(b"%PDF"):
        return "文档"
    if head.startswith(b"\x89PNG"):
        return "图片"
    if head.startswith(b"\xff\xd8\xff"):
        return "图片"
    if head.startswith(b"PK\x03\x04"):
        return "压缩包"
    if head.startswith(b"Rar!\x1a\x07"):
        return "压缩包"
    if head.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "压缩包"
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return "视频"
    return ""


def classify_file(path):
    ext = os.path.splitext(path)[1].lower()
    for label, exts in TYPE_MAP.items():
        if ext in exts:
            return label
    mime, _ = mimetypes.guess_type(path)
    if mime:
        if mime.startswith("video/"):
            return "视频"
        if mime.startswith("image/"):
            return "图片"
        if mime.startswith("audio/"):
            return "音频"
        if mime in ("application/pdf",):
            return "文档"
        if "zip" in mime or "compressed" in mime:
            return "压缩包"
    return _type_by_magic(path) or "其他"


def _file_item(path, size):
    try:
        st = os.stat(path)
        mtime = st.st_mtime
    except OSError:
        mtime = 0
    ext = os.path.splitext(path)[1].lower()
    return {
        "path": _norm(path),
        "name": os.path.basename(path),
        "dir": os.path.dirname(_norm(path)),
        "size_bytes": int(size),
        "type": classify_file(path),
        "ext": ext or "(无扩展名)",
        "modified_ts": mtime,
        "modified": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M") if mtime else "",
    }


def scan_large_files(options=None, log=None):
    """扫描指定目录下的大文件，返回 Top N 和类型统计。"""
    log = log or (lambda *_: None)
    options = options or {}
    min_size = int(options.get("min_size_bytes") or DEFAULT_MIN_SIZE)
    top_n = min(MAX_TOP_N, max(1, int(options.get("top_n") or DEFAULT_TOP_N)))
    roots, blocked_roots = _resolve_roots(options)
    heap = []
    errors = []
    scanned_files = 0
    scanned_bytes = 0

    for root in roots:
        log(f"扫描大文件: {root}")
        for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
            dirs[:] = [
                d for d in dirs
                if not _is_reparse(os.path.join(current, d))
                and not _is_excluded_dir(os.path.join(current, d))
                and not safety.is_protected(os.path.join(current, d))
            ]
            for name in files:
                path = os.path.join(current, name)
                if _is_reparse(path):
                    continue
                try:
                    size = os.path.getsize(path)
                except OSError as exc:
                    if len(errors) < PREVIEW_LIMIT:
                        errors.append({"path": _norm(path), "error": str(exc)})
                    continue
                scanned_files += 1
                scanned_bytes += size
                if size < min_size:
                    continue
                item = _file_item(path, size)
                entry = (size, item["path"], item)
                if len(heap) < top_n:
                    heapq.heappush(heap, entry)
                elif size > heap[0][0]:
                    heapq.heapreplace(heap, entry)

    files = [entry[2] for entry in sorted(heap, key=lambda x: x[0], reverse=True)]
    type_stats = {}
    for item in files:
        stat_item = type_stats.setdefault(item["type"], {"type": item["type"], "count": 0, "size_bytes": 0})
        stat_item["count"] += 1
        stat_item["size_bytes"] += item["size_bytes"]

    return {
        "roots": roots,
        "blocked_roots": blocked_roots,
        "files": files,
        "type_stats": sorted(type_stats.values(), key=lambda x: x["size_bytes"], reverse=True),
        "scanned_files": scanned_files,
        "scanned_bytes": scanned_bytes,
        "min_size_bytes": min_size,
        "top_n": top_n,
        "errors": errors,
    }


def preview_files(paths):
    safe, blocked = [], []
    for path in paths or []:
        p = _norm(path)
        if not p or not os.path.isfile(p) or safety.is_protected(p) or _is_reparse(p):
            blocked.append({"path": p or str(path), "reason": "不是可删除文件、受保护或重解析路径"})
            continue
        try:
            safe.append(_file_item(p, os.path.getsize(p)))
        except OSError as exc:
            blocked.append({"path": p, "reason": str(exc)})
    return {
        "files": safe[:PREVIEW_LIMIT],
        "blocked": blocked[:PREVIEW_LIMIT],
        "total_bytes": sum(item["size_bytes"] for item in safe),
        "truncated": len(safe) > PREVIEW_LIMIT,
    }


def _recycle_file(path):
    """使用 Windows 回收站删除；失败时不降级为永久删除。"""
    shell32 = ctypes.windll.shell32
    FO_DELETE = 3
    FOF_ALLOWUNDO = 0x40
    FOF_NOCONFIRMATION = 0x10
    FOF_NOERRORUI = 0x400
    FOF_SILENT = 0x4

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", ctypes.c_bool),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    op = SHFILEOPSTRUCTW()
    op.wFunc = FO_DELETE
    op.pFrom = path + "\0\0"
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI | FOF_SILENT
    result = shell32.SHFileOperationW(ctypes.byref(op))
    if result != 0 or op.fAnyOperationsAborted:
        raise OSError(f"回收站删除失败 code={result}")


def delete_files(paths, mode="recycle", log=None):
    log = log or (lambda *_: None)
    preview = preview_files(paths)
    deleted, failed = [], []
    for item in preview["files"]:
        path = item["path"]
        try:
            if mode == "permanent":
                os.remove(path)
            else:
                _recycle_file(path)
            deleted.append(item)
            log(f"已删除大文件({mode}): {path}")
        except OSError as exc:
            failed.append({"path": path, "error": str(exc)})
            log(f"[失败] 删除大文件: {path}: {exc}")
    return {
        "deleted": deleted,
        "deleted_count": len(deleted),
        "freed_bytes": sum(item["size_bytes"] for item in deleted),
        "failed": failed,
        "failed_count": len(failed),
        "blocked": preview["blocked"],
        "mode": mode,
    }
