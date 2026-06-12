"""硬盘空间清理：只处理低风险白名单缓存目录。"""
from __future__ import annotations

import fnmatch
import os
import shutil
import stat

from . import safety

PREVIEW_LIMIT = 40


def _norm(path):
    return safety._norm(os.path.expandvars(path or ""))


def _is_reparse(path):
    """跳过符号链接 / junction，避免清理时穿透到非预期目录。"""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _size_of(path):
    if not os.path.exists(path) or _is_reparse(path):
        return 0
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        total = 0
        for root, dirs, files in os.walk(path, topdown=True, followlinks=False):
            dirs[:] = [
                d for d in dirs
                if not _is_reparse(os.path.join(root, d))
            ]
            for name in files:
                full = os.path.join(root, name)
                if _is_reparse(full):
                    continue
                try:
                    total += os.path.getsize(full)
                except OSError:
                    continue
        return total
    except OSError:
        return 0


def _children_of(path, pattern=None):
    base = _norm(path)
    if not base or not os.path.isdir(base) or _is_reparse(base):
        return []
    result = []
    try:
        with os.scandir(base) as entries:
            for entry in entries:
                name = entry.name
                if pattern and not fnmatch.fnmatch(name.lower(), pattern.lower()):
                    continue
                full = _norm(entry.path)
                if full and not _is_reparse(full):
                    result.append(full)
    except OSError:
        return []
    return result


def _category(id, label, description, roots, pattern=None, risk="低"):
    paths = []
    for root in roots:
        paths.extend(_children_of(root, pattern=pattern))
    paths = list(dict.fromkeys(paths))
    safe, blocked = safety.filter_safe(paths)
    sizes = {p: _size_of(p) for p in safe}
    size_bytes = sum(sizes.values())
    return {
        "id": id,
        "label": label,
        "description": description,
        "risk": risk,
        "size_bytes": size_bytes,
        "item_count": len(safe),
        "blocked": blocked,
        "paths": safe[:PREVIEW_LIMIT],
        "truncated": len(safe) > PREVIEW_LIMIT,
        "_all_paths": safe,
        "_sizes": sizes,
    }


def _definitions():
    local = os.environ.get("LOCALAPPDATA", "")
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    temp_roots = list(dict.fromkeys([
        os.environ.get("TEMP", ""),
        os.environ.get("TMP", ""),
        os.path.join(local, "Temp") if local else "",
    ]))
    return [
        {
            "id": "user-temp",
            "label": "用户临时文件",
            "description": "清理当前用户的临时目录内容，通常可安全删除。",
            "roots": temp_roots,
        },
        {
            "id": "windows-temp",
            "label": "系统临时文件",
            "description": "清理 Windows Temp 目录内容，正在使用的文件会自动跳过。",
            "roots": [os.path.join(system_root, "Temp")],
        },
        {
            "id": "thumbnail-cache",
            "label": "缩略图缓存",
            "description": "清理资源管理器缩略图数据库，之后浏览图片文件夹会自动重建。",
            "roots": [os.path.join(local, "Microsoft", "Windows", "Explorer") if local else ""],
            "pattern": "thumbcache_*.db",
        },
        {
            "id": "delivery-optimization",
            "label": "传递优化缓存",
            "description": "清理 Windows 更新/商店下载分发缓存，可能释放较多空间。",
            "roots": [
                os.path.join(
                    system_root,
                    "ServiceProfiles",
                    "NetworkService",
                    "AppData",
                    "Local",
                    "Microsoft",
                    "Windows",
                    "DeliveryOptimization",
                    "Cache",
                )
            ],
            "risk": "中",
        },
    ]


def _public(cat):
    return {k: v for k, v in cat.items() if not k.startswith("_")}


def scan_categories():
    """返回所有可清理类别的估算结果。"""
    result = []
    for spec in _definitions():
        result.append(_public(_category(**spec)))
    return result


def preview_categories(ids):
    """按类别生成 dry-run 预览，不做删除。"""
    wanted = set(ids or [])
    result = []
    for spec in _definitions():
        if spec["id"] not in wanted:
            continue
        result.append(_public(_category(**spec)))
    return result


def _delete_one(path):
    if safety.is_protected(path) or _is_reparse(path) or not os.path.exists(path):
        return False, 0, "受保护、不存在或重解析路径"
    size = _size_of(path)
    try:
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
        return True, size, ""
    except OSError as exc:
        return False, 0, str(exc)


def clean_categories(ids, log=None):
    """执行清理，返回每个类别的释放空间与失败项。"""
    log = log or (lambda *_: None)
    wanted = set(ids or [])
    summary = []
    for spec in _definitions():
        if spec["id"] not in wanted:
            continue
        cat = _category(**spec)
        log(f"===== 开始清理: {cat['label']} =====")
        deleted, failed = [], []
        freed = 0
        for path in cat["_all_paths"]:
            ok, size, error = _delete_one(path)
            if ok:
                deleted.append(path)
                freed += size
                log(f"已清理: {path}")
            else:
                failed.append({"path": path, "error": error})
                log(f"[跳过/失败] {path}: {error}")
        if cat["blocked"]:
            for path in cat["blocked"]:
                log(f"[拒绝] 受保护路径，跳过: {path}")
        log(f"===== 完成: {cat['label']}，释放 {freed} 字节 =====")
        summary.append({
            "id": cat["id"],
            "label": cat["label"],
            "freed_bytes": freed,
            "deleted_count": len(deleted),
            "failed": failed[:PREVIEW_LIMIT],
            "failed_count": len(failed),
            "blocked": cat["blocked"],
        })
    return summary
