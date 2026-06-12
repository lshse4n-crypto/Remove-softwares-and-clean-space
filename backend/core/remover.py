"""卸载执行：官方卸载 + 强力清理。

强力清理流程（沿用 CorpLink 卸载脚本）：
  杀进程 -> sc stop/delete 服务 -> robocopy /MIR 空目录强删树
  (失败再 takeown + icacls + rd) -> 清残留注册表键 -> 清数据目录
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid

from . import detect, pending, rules, safety

_NO_WINDOW = 0x08000000


def _run(args, timeout=None):
    """运行外部命令，返回 (returncode, stdout+stderr)。"""
    try:
        proc = subprocess.run(
            args, capture_output=True, text=True,
            timeout=timeout, creationflags=_NO_WINDOW,
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT"
    except Exception as exc:  # pragma: no cover
        return -2, str(exc)


class Remover:
    def __init__(self, log=None, backups_dir=None, data_dir=None):
        self.log = log or (lambda *_: None)
        self.backups_dir = backups_dir or os.path.join(os.getcwd(), "backups")
        self.data_dir = data_dir or os.path.dirname(self.backups_dir) or os.getcwd()

    # ---------- 官方卸载 ----------
    def run_official(self, app, timeout=180):
        cmd = app.get("quiet_uninstall_string") or app.get("uninstall_string")
        if not cmd:
            self.log("无官方卸载命令，跳过。")
            return False
        self.log(f"调用官方卸载: {cmd}")
        # 用 shell 解析卸载串（其中常含参数与引号）
        try:
            proc = subprocess.run(
                cmd, shell=True, capture_output=True, text=True,
                timeout=timeout, creationflags=_NO_WINDOW,
            )
            self.log(f"官方卸载结束 code={proc.returncode}")
            return proc.returncode in (0, 3010, 1605)  # 1605=已不存在
        except subprocess.TimeoutExpired:
            self.log("官方卸载超时（可能弹出了交互/密码窗口），转入强力清理。")
            return False
        except Exception as exc:
            self.log(f"官方卸载异常: {exc}")
            return False

    # ---------- 进程 ----------
    def kill_processes(self, roots, extra_name_tokens=None):
        info = detect.get_processes_under(roots)
        for pid, name, exe in info:
            self.log(f"结束进程 {name} (pid={pid})")
            _run(["taskkill", "/F", "/T", "/PID", str(pid)])
        for token in (extra_name_tokens or []):
            if token:
                _run(["taskkill", "/F", "/T", "/IM", token])

    # ---------- 服务 ----------
    def _run_selfprotect_unlock(self, roots, prof):
        """安装目录下若有"自保护解除程序"（如飞连的 CloseSelfProtectForUninstall.exe），先运行。"""
        if not prof:
            return
        for root in roots:
            if not root:
                continue
            for rel in (prof.get("selfprotect") or []):
                exe = os.path.join(root, rel)
                if os.path.isfile(exe):
                    self.log(f"运行自保护解除程序: {exe}")
                    _run([exe], timeout=60)
                    time.sleep(1)
                    return

    def _taskkill_profile(self, prof):
        """按规则里的进程名兜底结束相关进程（不依赖 psutil）。"""
        if not prof:
            return
        for im in (prof.get("processes") or []):
            _run(["taskkill", "/F", "/T", "/IM", im])

    def _delete_profile_services(self, prof):
        """删除规则里显式列出的服务（精确名，绕过 psutil 探测不到的情况）。"""
        if not prof:
            return
        for svc in (prof.get("services") or []):
            self.log(f"停止并删除服务 {svc}")
            _run(["sc", "stop", svc])
            _run(["sc", "delete", svc])

    def remove_services(self, roots):
        """删除二进制路径位于安装目录之下的 Windows 服务（探测得到的）。"""
        for svc in detect.get_services_under(roots):
            self.log(f"停止并删除服务 {svc}")
            _run(["sc", "stop", svc])
            _run(["sc", "delete", svc])

    # ---------- 目录强删 ----------
    def remove_tree(self, path):
        path = safety._norm(path)
        if not path or not os.path.exists(path):
            return True
        if safety.is_protected(path):
            self.log(f"[拒绝] 受保护路径，跳过删除: {path}")
            return False

        self.log(f"删除目录: {path}")
        # 1) 普通删除
        try:
            shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass
        if not os.path.exists(path):
            return True

        # 2) robocopy 用空目录镜像清空（绕过长路径/占用）
        empty = os.path.join(tempfile.gettempdir(), "aisp_empty_" + uuid.uuid4().hex)
        try:
            os.makedirs(empty, exist_ok=True)
            _run(["robocopy", empty, path, "/MIR", "/NFL", "/NDL", "/NJH", "/NJS", "/NC", "/NS", "/NP"])
        finally:
            shutil.rmtree(empty, ignore_errors=True)
        try:
            os.rmdir(path)
        except OSError:
            pass
        if not os.path.exists(path):
            return True

        # 3) 接管权限后强删
        _run(["takeown", "/f", path, "/r", "/d", "y"])
        _run(["icacls", path, "/grant", "Administrators:F", "/t", "/c", "/q"])
        _run(["cmd", "/c", "rd", "/s", "/q", path])

        ok = not os.path.exists(path)
        self.log(("已删除: " if ok else "[失败] 可能被占用，建议重启后再删: ") + path)
        return ok

    # ---------- 注册表 ----------
    def remove_registry(self, reg_path):
        if not reg_path:
            return False
        # 键本来就不存在 → 视为已清理，静默跳过（不报"失败"）。
        if not safety.registry_exists(reg_path):
            return True
        code, _ = _run(["reg", "delete", reg_path, "/f"])
        ok = code == 0
        self.log(("已删除注册表键: " if ok else "删除注册表键失败: ") + reg_path)
        return ok

    # ---------- 完整清理 ----------
    def force_clean(self, app, backup=True):
        """对单个程序执行强力清理。返回结果 dict。"""
        result = {"name": app.get("name"), "deleted": [], "blocked": [], "failed": []}

        prof = rules.match_profile(app)
        if prof:
            self.log(f"命中专项规则: {prof.get('label')}")

        det = detect.detect_all(app)
        roots = det["install_roots"]
        data_dirs = det["data_dirs"]

        # 进程名 token（兜底 taskkill）
        name_token = re.sub(r"[^0-9a-zA-Z]", "", app.get("name", ""))
        extra = [name_token + ".exe"] if len(name_token) >= 4 else []

        self.kill_processes(roots, extra)
        self._run_selfprotect_unlock(roots, prof)
        self._taskkill_profile(prof)
        self.remove_services(roots)
        self._delete_profile_services(prof)
        self.kill_processes(roots, extra)
        self._taskkill_profile(prof)
        time.sleep(2)

        if backup and (app.get("reg_path") or "").strip():
            safety.backup_registry(app.get("reg_path", "").strip(), self.backups_dir, self.log)

        all_dirs = list(dict.fromkeys(roots + data_dirs))
        safe, blocked = safety.filter_safe(all_dirs)
        for b in blocked:
            self.log(f"[拒绝] 受保护路径，跳过: {b}")
        result["blocked"] = blocked

        for d in safe:
            if self.remove_tree(d):
                result["deleted"].append(d)
            else:
                result["failed"].append(d)

        # 额外注册表键（规则表里配置的，如 HKLM\SOFTWARE\CorpLink）
        extra_regs_done = []
        if prof:
            for r in (prof.get("extra_reg") or []):
                if not safety.registry_exists(r):
                    continue  # 这台机器没有这份键（如 64 位无 WOW6432Node），跳过
                if backup:
                    safety.backup_registry(r, self.backups_dir, self.log)
                if self.remove_registry(r):
                    extra_regs_done.append(r)
        result["deleted"].extend(extra_regs_done)

        # 只有目录都删成功时才删「卸载信息」注册表；否则保留，避免控制面板/本工具再也扫不到
        reg_path = (app.get("reg_path") or "").strip()
        if reg_path:
            if not result["failed"]:
                if self.remove_registry(reg_path):
                    result["deleted"].append(reg_path)
            else:
                self.log(
                    "因安装目录未删干净，已跳过删除「卸载信息」注册表项，"
                    "避免控制面板/本工具再也扫不到它。"
                )

        # 有删不掉的目录（多为被占用的驱动/锁定文件）→ 登记重启续删
        if result["failed"]:
            scheduled = pending.schedule(
                self.data_dir,
                dirs=result["failed"],
                regs=[reg_path] if reg_path else [],
                log=self.log,
            )
            if scheduled:
                self.log(">>> 部分文件被占用，已安排【重启后自动续删】。请重启电脑。 <<<")
            else:
                self.log(">>> 部分文件被占用，建议重启电脑后再扫描清理一次。 <<<")

        return result

    # ---------- 预览（dry-run，不执行任何删除） ----------
    def preview(self, app):
        det = detect.detect_all(app)
        all_dirs = list(dict.fromkeys(det["install_roots"] + det["data_dirs"]))
        safe, blocked = safety.filter_safe(all_dirs)
        return {
            "name": app.get("name"),
            "has_official": bool(app.get("quiet_uninstall_string") or app.get("uninstall_string")),
            "install_roots": det["install_roots"],
            "data_dirs": det["data_dirs"],
            "processes": [{"pid": p, "name": n, "exe": e} for p, n, e in det["processes"]],
            "services": det["services"],
            "reg_path": app.get("reg_path", ""),
            "will_delete": safe,
            "blocked": blocked,
            "has_psutil": det["has_psutil"],
        }
