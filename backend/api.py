"""pywebview JS API 桥：前端通过 window.pywebview.api.* 调用这些方法。

约定：
- 所有方法返回可 JSON 序列化的 dict / list。
- 耗时的卸载在后台线程执行，通过 window.evaluate_js 调用前端
  window.__onLog / window.__onDone 实时回推日志与结果。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading

import webview

from core import detect, disk_cleaner, large_files, macos_corplink, pending, rules, scanner
from core.remover import Remover

_NO_WINDOW = 0x08000000


def _app_data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "PangdunXiaoxiaole")
    os.makedirs(d, exist_ok=True)
    return d


class Api:
    def __init__(self):
        # 注意：不要在 api 上保存 window 引用，否则 api<->window 形成循环引用，
        # pywebview 注入 JS API 时会无限递归（卡死 + scan 方法注入失败）。
        self._cache = {}  # id -> app dict
        self.data_dir = _app_data_dir()
        self.backups_dir = os.path.join(self.data_dir, "backups")
        self.log_file = os.path.join(self.data_dir, "uninstall.log")
        self._busy = False

    # ---------- 通过 pywebview 全局列表取当前窗口（避免循环引用） ----------
    @staticmethod
    def _window():
        wins = getattr(webview, "windows", None)
        return wins[0] if wins else None

    # ---------- 日志回推 ----------
    def _push_log(self, message):
        line = str(message)
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
        win = self._window()
        if win is not None:
            try:
                win.evaluate_js(f"window.__onLog && window.__onLog({json.dumps(line)})")
            except Exception:
                pass

    def _push_done(self, payload):
        win = self._window()
        if win is not None:
            try:
                win.evaluate_js(
                    f"window.__onDone && window.__onDone({json.dumps(payload)})"
                )
            except Exception:
                pass

    # ---------- 重启续删 ----------
    def has_pending(self):
        return {"ok": True, "pending": pending.has_pending(self.data_dir)}

    def run_pending_cleanup(self):
        """有"重启续删"待办时，在后台线程把上次没删干净的项再清一遍。"""
        if not pending.has_pending(self.data_dir):
            return {"ok": True, "pending": False}
        if self._busy:
            return {"ok": False, "error": "正在执行其它任务，请稍候。"}
        self._busy = True
        threading.Thread(target=self._pending_worker, daemon=True).start()
        return {"ok": True, "pending": True, "started": True}

    def _pending_worker(self):
        try:
            self._push_log("===== 检测到上次未删干净的项，开始重启续删 =====")
            remover = Remover(log=self._push_log, backups_dir=self.backups_dir, data_dir=self.data_dir)
            pending.run_pending(self.data_dir, remover, log=self._push_log)
        except Exception as exc:
            self._push_log(f"[错误] 重启续删失败: {exc}")
        finally:
            self._busy = False
            self._push_done({"summary": [], "pending_done": True})

    # ---------- 扫描 ----------
    def scan(self):
        apps = scanner.scan_installed()
        self._cache = {a["id"]: a for a in apps}
        return {"ok": True, "apps": apps}

    # ---------- 预览（不删除任何东西） ----------
    def preview(self, ids):
        remover = Remover(log=lambda *_: None, backups_dir=self.backups_dir, data_dir=self.data_dir)
        previews = []
        for app_id in ids or []:
            app = self._cache.get(app_id)
            if app:
                if sys.platform == "darwin" and macos_corplink.is_corplink_app(app):
                    previews.append(macos_corplink.preview())
                else:
                    previews.append(remover.preview(app))
        return {"ok": True, "previews": previews}

    # ---------- 空间清理 ----------
    def scan_disk(self):
        return {"ok": True, "categories": disk_cleaner.scan_categories()}

    def preview_disk(self, ids):
        return {"ok": True, "previews": disk_cleaner.preview_categories(ids)}

    def clean_disk(self, ids):
        if self._busy:
            return {"ok": False, "error": "正在执行其它任务，请稍候。"}
        if not ids:
            return {"ok": False, "error": "未选择要清理的类别。"}
        self._busy = True
        threading.Thread(target=self._disk_clean_worker, args=(ids,), daemon=True).start()
        return {"ok": True, "started": len(ids)}

    def _disk_clean_worker(self, ids):
        summary = []
        try:
            self._push_log("===== 开始空间清理 =====")
            summary = disk_cleaner.clean_categories(ids, log=self._push_log)
            self._push_log("空间清理任务结束。")
        except Exception as exc:
            self._push_log(f"[错误] 空间清理失败: {exc}")
            summary = [{"error": str(exc)}]
        finally:
            self._busy = False
            self._push_done({"summary": summary, "disk_done": True})

    # ---------- 大文件发现 ----------
    def large_file_roots(self):
        return {"ok": True, "roots": large_files.scan_roots()}

    def scan_large_files(self, options=None):
        try:
            result = large_files.scan_large_files(options, log=self._push_log)
            return {"ok": True, "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def preview_large_files(self, paths):
        return {"ok": True, "preview": large_files.preview_files(paths)}

    def delete_large_files(self, paths, mode="recycle"):
        if self._busy:
            return {"ok": False, "error": "正在执行其它任务，请稍候。"}
        if not paths:
            return {"ok": False, "error": "未选择要删除的大文件。"}
        self._busy = True
        threading.Thread(target=self._large_file_delete_worker, args=(paths, mode), daemon=True).start()
        return {"ok": True, "started": len(paths)}

    def _large_file_delete_worker(self, paths, mode):
        summary = []
        try:
            self._push_log("===== 开始删除大文件 =====")
            summary = [large_files.delete_files(paths, mode=mode, log=self._push_log)]
            self._push_log("大文件删除任务结束。")
        except Exception as exc:
            self._push_log(f"[错误] 大文件删除失败: {exc}")
            summary = [{"error": str(exc)}]
        finally:
            self._busy = False
            self._push_done({"summary": summary, "large_done": True})

    def open_file_location(self, path):
        p = os.path.normpath(str(path or "").strip().strip('"'))
        if not p or not os.path.exists(p):
            return {"ok": False, "error": "文件不存在。"}
        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-R", p])
            else:
                subprocess.Popen(["explorer", "/select,", p], creationflags=_NO_WINDOW)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "path": p}

    # ---------- 卸载（后台线程执行） ----------
    def uninstall(self, ids, options=None):
        if self._busy:
            return {"ok": False, "error": "正在执行上一次卸载，请稍候。"}
        options = options or {}
        apps = [self._cache[i] for i in (ids or []) if i in self._cache]
        if not apps:
            return {"ok": False, "error": "未选择有效的程序。"}

        self._busy = True
        threading.Thread(
            target=self._uninstall_worker, args=(apps, options), daemon=True
        ).start()
        return {"ok": True, "started": len(apps)}

    def _uninstall_worker(self, apps, options):
        try_official = options.get("official", True)
        clean = options.get("clean", True)
        backup = options.get("backup", True)
        force_only = options.get("force_only", False)

        remover = Remover(log=self._push_log, backups_dir=self.backups_dir, data_dir=self.data_dir)
        summary = []

        for app in apps:
            name = app.get("name", "?")
            self._push_log(f"===== 开始卸载: {name} =====")
            try:
                if sys.platform == "darwin" and macos_corplink.is_corplink_app(app):
                    result = macos_corplink.uninstall(
                        log=self._push_log,
                        try_official=(not force_only and try_official),
                    )
                    summary.append(result)
                elif not force_only and try_official:
                    remover.run_official(app)
                    if force_only or clean:
                        result = remover.force_clean(app, backup=backup)
                        summary.append(result)
                    else:
                        summary.append({"name": name, "deleted": [], "blocked": [], "failed": []})
                elif force_only or clean:
                    result = remover.force_clean(app, backup=backup)
                    summary.append(result)
                else:
                    summary.append({"name": name, "deleted": [], "blocked": [], "failed": []})
                self._push_log(f"===== 完成: {name} =====")
            except Exception as exc:
                self._push_log(f"[错误] {name}: {exc}")
                summary.append({"name": name, "error": str(exc)})

        self._busy = False
        self._push_log("全部任务结束。")
        self._push_done({"summary": summary})

    # ---------- 一键「学习」成规则 ----------
    def learn_rule(self, app_id):
        """把选中程序的探测结果存成一条外置规则（下次遇到同款自动增强）。"""
        app = self._cache.get(app_id)
        if not app:
            return {"ok": False, "error": "未找到该程序，请重新扫描。"}
        try:
            det = detect.detect_all(app)
            profile = rules.build_profile_from_detection(app, det)
            saved = rules.save_external_profile(profile)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        return {
            "ok": True,
            "profile": {k: v for k, v in saved.items() if k != "source"},
            "path": rules.external_rules_path(),
            "counts": {
                "processes": len(saved.get("processes", [])),
                "services": len(saved.get("services", [])),
                "data_dirs": len(saved.get("data_dirs", [])),
            },
        }

    def open_rules(self):
        """打开外置规则文件，便于高级用户手动编辑；不存在则先建一份模板。"""
        path = rules.external_rules_path()
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write('{\n  "profiles": []\n}\n')
        try:
            os.startfile(path)  # noqa: S606
        except Exception:
            pass
        return {"ok": True, "path": path}

    # ---------- 打开日志 / 备份目录 ----------
    def open_log(self):
        if os.path.exists(self.log_file):
            try:
                os.startfile(self.log_file)  # noqa: S606
            except Exception:
                pass
        return {"ok": True, "path": self.log_file}

    def open_backups(self):
        os.makedirs(self.backups_dir, exist_ok=True)
        try:
            subprocess.Popen(["explorer", self.backups_dir], creationflags=_NO_WINDOW)
        except Exception:
            pass
        return {"ok": True, "path": self.backups_dir}
