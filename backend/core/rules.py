"""顽固软件「专项规则表」。

灵感参考开源 Bulk Crap Uninstaller / DeepPurge 的做法：
- 永远先用官方卸载器（在 remover 里实现），规则表只负责"强力清理"阶段的增强；
- 用一张可扩展的配置表描述每类顽固软件的进程名、服务名、自保护程序、固定数据目录、
  额外注册表键。遇到新的顽固软件，往 PROFILES 里加一条即可，无需改其它代码。

每条规则字段：
  id            唯一标识
  label         展示名
  match         命中条件（任一关键字命中即算匹配，全部小写比较）：
                  name      —— 程序显示名包含
                  publisher —— 发行商包含
                  install   —— 安装路径包含
  processes     需要按进程名结束的 exe（不依赖 psutil）
  services      需要 sc stop/delete 的服务名（精确名）
  selfprotect   安装根目录下的"自保护解除程序"相对路径（删文件前先运行）
  data_dirs     固定残留数据目录（支持 %ENV% 展开），强力清理时一并删除
  extra_reg     额外要删除的注册表键（reg.exe 完整路径）
"""
from __future__ import annotations

import json
import os
import re

PROFILES = [
    {
        "id": "corplink",
        "label": "飞连 / CorpLink（火山引擎企业终端）",
        "match": {
            "name": ["飞连", "corplink"],
            "publisher": ["volcengine", "corplink", "bytedance", "字节"],
            "install": ["corplink"],
        },
        "processes": [
            "CorpLink.exe", "corplink-service.exe", "corplink-helper.exe",
            "corplink-uc.exe", "corplink-wsc.exe", "plg-knightedge.exe",
            "Uninstall.exe",
        ],
        "services": [
            "com.volcengine.corplink.service",
            "com.volcengine.corplink.watcher.service",
            "CorpLink-MDM",
            "corplinksecbase",
        ],
        "selfprotect": [
            r"current\CloseSelfProtectForUninstall.exe",
            r"CloseSelfProtectForUninstall.exe",
        ],
        "data_dirs": [
            r"%ProgramData%\CorpLink",
            r"%LOCALAPPDATA%\corplink-ow",
            r"%APPDATA%\CorpLink",
        ],
        "extra_reg": [
            r"HKLM\SOFTWARE\CorpLink",
            r"HKLM\SOFTWARE\WOW6432Node\CorpLink",
        ],
    },
]


def _expand(path):
    return os.path.expandvars(path) if path else path


# ---------- 外置规则（可选叠加层，不重新打包就能扩展） ----------
def _data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "PangdunXiaoxiaole")


def external_rules_path():
    return os.path.join(_data_dir(), "rules.json")


def _sanitize_profile(p):
    """把任意 dict 规整成合法 profile，缺字段补默认，防止脏数据导致崩溃。"""
    if not isinstance(p, dict):
        return None
    m = p.get("match") or {}
    if not isinstance(m, dict):
        m = {}

    def _strlist(v):
        if isinstance(v, str):
            return [v]
        if isinstance(v, list):
            return [str(x) for x in v if x]
        return []

    prof = {
        "id": str(p.get("id") or "").strip() or "custom",
        "label": str(p.get("label") or p.get("id") or "自定义规则"),
        "match": {
            "name": [s.lower() for s in _strlist(m.get("name"))],
            "publisher": [s.lower() for s in _strlist(m.get("publisher"))],
            "install": [s.lower() for s in _strlist(m.get("install"))],
        },
        "processes": _strlist(p.get("processes")),
        "services": _strlist(p.get("services")),
        "selfprotect": _strlist(p.get("selfprotect")),
        "data_dirs": _strlist(p.get("data_dirs")),
        "extra_reg": _strlist(p.get("extra_reg")),
        "source": "external",
    }
    return prof


def load_external_profiles():
    """读取 %LOCALAPPDATA%\\PangdunXiaoxiaole\\rules.json；不存在/损坏则返回空表。"""
    path = external_rules_path()
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return []
    items = raw.get("profiles", raw) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        prof = _sanitize_profile(it)
        if prof and (prof["match"]["name"] or prof["match"]["publisher"] or prof["match"]["install"]):
            out.append(prof)
    return out


def all_profiles():
    """外置规则在前（可覆盖内置），内置规则保底在后。"""
    return load_external_profiles() + PROFILES


def _profile_matches(prof, name, publisher, install, uninstall):
    m = prof.get("match", {})
    if any(k in name for k in m.get("name", [])):
        return True
    if any(k in publisher for k in m.get("publisher", [])):
        return True
    if any(k in install or k in uninstall for k in m.get("install", [])):
        return True
    return False


def match_profile(app):
    """返回命中的规则 dict（外置优先，内置保底），未命中返回 None。"""
    name = (app.get("name") or "").lower()
    publisher = (app.get("publisher") or "").lower()
    install = (app.get("install_location") or "").lower()
    uninstall = (app.get("uninstall_string") or "").lower()

    for prof in all_profiles():
        if _profile_matches(prof, name, publisher, install, uninstall):
            return prof
    return None


# ---------- 一键「学习」：把探测结果存成一条外置规则 ----------
def _collapse_env(path):
    """把绝对路径里的已知前缀折叠回 %ENV%，让学到的规则更通用。"""
    if not path:
        return path
    norm = os.path.normpath(path)
    low = norm.lower()
    for var in ("ProgramData", "LOCALAPPDATA", "APPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if base and low.startswith(os.path.normpath(base).lower()):
            return "%" + var + "%" + norm[len(os.path.normpath(base)):]
    return norm


def build_profile_from_detection(app, det):
    """根据 app 信息 + detect_all 结果，生成一条候选规则（供用户确认/保存）。"""
    name = app.get("name") or ""
    publisher = app.get("publisher") or ""
    install = app.get("install_location") or ""

    name_token = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]", "", name).lower()
    install_base = os.path.basename(os.path.normpath(install)).lower() if install else ""

    match_name = [t for t in {name_token} if len(t) >= 2]
    match_publisher = [publisher.lower()] if publisher else []
    match_install = [t for t in {install_base} if len(t) >= 3]

    processes = sorted({(p[1] or "") for p in det.get("processes", []) if p[1]})
    services = sorted({s for s in det.get("services", []) if s})
    data_dirs = [_collapse_env(d) for d in det.get("data_dirs", [])]

    rid = (re.sub(r"[^0-9a-z]", "", (name_token or install_base or "custom")) or "custom")[:24]
    return {
        "id": rid,
        "label": name or rid,
        "match": {"name": match_name, "publisher": match_publisher, "install": match_install},
        "processes": processes,
        "services": services,
        "selfprotect": [],
        "data_dirs": data_dirs,
        "extra_reg": [],
    }


def save_external_profile(profile):
    """把一条规则写入外置 rules.json（按 id 去重覆盖）。返回保存后的 profile。"""
    prof = _sanitize_profile(profile)
    if not prof:
        raise ValueError("规则格式不合法")

    os.makedirs(_data_dir(), exist_ok=True)
    existing = []
    path = external_rules_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            items = raw.get("profiles", raw) if isinstance(raw, dict) else raw
            if isinstance(items, list):
                existing = items
        except Exception:
            existing = []

    merged = [it for it in existing if isinstance(it, dict) and str(it.get("id")) != prof["id"]]
    # 存盘时去掉运行期附加的 source 字段
    to_store = {k: v for k, v in prof.items() if k != "source"}
    merged.append(to_store)

    with open(path, "w", encoding="utf-8") as f:
        json.dump({"profiles": merged}, f, ensure_ascii=False, indent=2)
    return prof


def profile_data_dirs(prof):
    """规则里配置的固定数据目录（展开环境变量、仅返回存在的）。"""
    dirs = []
    for raw in (prof.get("data_dirs") or []):
        p = os.path.normpath(_expand(raw))
        if p and os.path.isdir(p):
            dirs.append(p)
    return dirs
