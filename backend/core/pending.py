"""重启续删：被占用（驱动/锁定文件）删不掉时，登记到待办，下次开机自动清。

参考 BCUninstaller / 各类卸载器对"重启后清理"的做法，这里用最稳的两段式：
1. schedule(): 把删不掉的目录/注册表写入 pending.json，并在 HKCU RunOnce 注册
   下次登录时用 --finish-cleanup 重新拉起本程序（exe 自带管理员清单，会自动提权）。
2. run_pending(): 程序启动时若发现 pending.json，逐条再删一遍，成功后清空。
"""
from __future__ import annotations

import json
import os
import sys
import winreg

_RUNONCE = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
_RUNONCE_NAME = "PangdunXiaoxiaoleCleanup"


def _pending_file(data_dir):
    return os.path.join(data_dir, "pending_cleanup.json")


def _self_command():
    """返回"重新拉起自身并执行续删"的命令行。

    打包成 exe 时 sys.frozen 为真，直接用 exe；开发态用 python main.py。
    """
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --finish-cleanup'
    main_py = os.path.abspath(sys.argv[0])
    return f'"{sys.executable}" "{main_py}" --finish-cleanup'


def schedule(data_dir, dirs, regs, log=None):
    """把删不掉的目录/注册表登记到待办，并注册 RunOnce。"""
    dirs = [d for d in (dirs or []) if d]
    regs = [r for r in (regs or []) if r]
    if not dirs and not regs:
        return False

    os.makedirs(data_dir, exist_ok=True)
    payload = {"dirs": dirs, "regs": regs}
    try:
        with open(_pending_file(data_dir), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except Exception as exc:  # pragma: no cover
        if log:
            log(f"登记重启续删失败: {exc}")
        return False

    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUNONCE) as key:
            winreg.SetValueEx(key, _RUNONCE_NAME, 0, winreg.REG_SZ, _self_command())
    except Exception as exc:  # pragma: no cover
        if log:
            log(f"注册 RunOnce 失败: {exc}")
        return False

    if log:
        log("已登记重启续删：下次开机会自动再清理一次未删干净的项。")
    return True


def has_pending(data_dir):
    return os.path.isfile(_pending_file(data_dir))


def run_pending(data_dir, remover, log=None):
    """读取待办，逐条再删；全部成功则清空待办文件。返回是否全部成功。"""
    pf = _pending_file(data_dir)
    if not os.path.isfile(pf):
        return True
    try:
        with open(pf, "r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        try:
            os.remove(pf)
        except OSError:
            pass
        return True

    dirs = payload.get("dirs", [])
    regs = payload.get("regs", [])
    if log:
        log(f"开始重启后续删：{len(dirs)} 个目录 / {len(regs)} 个注册表项")

    still_dirs = []
    for d in dirs:
        if remover.remove_tree(d):
            pass
        else:
            still_dirs.append(d)

    for r in regs:
        remover.remove_registry(r)

    if still_dirs:
        payload["dirs"] = still_dirs
        payload["regs"] = []
        try:
            with open(pf, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        if log:
            log(f"仍有 {len(still_dirs)} 个目录未删干净，将再次尝试。")
        return False

    try:
        os.remove(pf)
    except OSError:
        pass
    if log:
        log("重启续删完成，全部清理干净。")
    return True
