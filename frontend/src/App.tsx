import { useEffect, useMemo, useState } from "react";
import { Button, Switch } from "animal-island-ui";
import { api } from "./api";
import type { AppItem, PreviewItem, UninstallOptions } from "./types";
import AppList from "./components/AppList";
import LogPanel from "./components/LogPanel";
import ConfirmModal from "./components/ConfirmModal";
import DiskCleanupPanel from "./components/DiskCleanupPanel";
import logoPixel from "./assets/logoPixel";

export default function App() {
  const [apps, setApps] = useState<AppItem[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [query, setQuery] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [scanning, setScanning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("准备就绪");
  const [activeTab, setActiveTab] = useState<"uninstall" | "cleanup">("uninstall");

  const [modalOpen, setModalOpen] = useState(false);
  const [previews, setPreviews] = useState<PreviewItem[]>([]);
  const [forceOnly, setForceOnly] = useState(false);
  const [previewOnly, setPreviewOnly] = useState(false);

  const [optOfficial, setOptOfficial] = useState(true);
  const [optClean, setOptClean] = useState(true);
  const [optBackup, setOptBackup] = useState(true);

  // 注册后端日志回推
  useEffect(() => {
    window.__onLog = (line: string) => setLogs((prev) => [...prev, line]);
    window.__onDone = (payload) => {
      setBusy(false);
      if (payload?.disk_done) {
        setStatus("空间清理完成，建议重新扫描确认");
      } else if (payload?.large_done) {
        setStatus("大文件清理完成，建议重新扫描确认");
      } else {
        setStatus("卸载完成，建议重新扫描确认");
      }
    };
    return () => {
      window.__onLog = undefined;
      window.__onDone = undefined;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return apps;
    return apps.filter(
      (a) =>
        a.name.toLowerCase().includes(q) ||
        a.publisher.toLowerCase().includes(q) ||
        a.install_location.toLowerCase().includes(q)
    );
  }, [apps, query]);

  async function doScan() {
    setScanning(true);
    setStatus("正在扫描已安装程序…");
    try {
      const list = await api.scan();
      setApps(list);
      setPicked(new Set());
      setStatus(`扫描完成，共 ${list.length} 个程序`);
    } catch (e) {
      setStatus("扫描失败：" + String(e));
    } finally {
      setScanning(false);
    }
  }

  useEffect(() => {
    doScan();
    // 启动时若有"重启续删"待办（上次有文件被占用没删干净），自动再清一遍
    (async () => {
      try {
        if (await api.hasPending()) {
          setBusy(true);
          setStatus("检测到上次未删干净的项，正在重启后续删…");
          await api.runPendingCleanup();
        }
      } catch {
        /* ignore */
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggle(id: string) {
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  async function openConfirm(asForceOnly: boolean, asPreviewOnly = false) {
    if (picked.size === 0) {
      setStatus("请先勾选要卸载的程序");
      return;
    }
    setForceOnly(asForceOnly);
    setPreviewOnly(asPreviewOnly);
    setPreviews([]);
    setModalOpen(true);
    const ids = [...picked];
    const pv = await api.preview(ids);
    setPreviews(pv);
  }

  async function confirmUninstall() {
    const ids = [...picked];
    const options: UninstallOptions = {
      official: optOfficial,
      clean: optClean,
      backup: optBackup,
      force_only: forceOnly,
    };
    setBusy(true);
    setLogs([]);
    setStatus("正在卸载…");
    const res = await api.uninstall(ids, options);
    if (!res?.ok) {
      setBusy(false);
      setStatus("无法开始：" + (res?.error || "未知错误"));
      return;
    }
    setModalOpen(false);
  }

  async function learnSelected() {
    if (picked.size !== 1) {
      setStatus("请只勾选 1 个程序再「记住为规则」");
      return;
    }
    const id = [...picked][0];
    const appName = apps.find((a) => a.id === id)?.name ?? id;
    setStatus(`正在学习「${appName}」的特征…`);
    try {
      const res = await api.learnRule(id);
      if (res?.ok) {
        const c = res.counts;
        const detail = c ? `进程 ${c.processes} · 服务 ${c.services} · 目录 ${c.data_dirs}` : "";
        setStatus(`已记住规则：${res.profile?.label ?? appName}（${detail}）。以后遇到同款会自动增强。`);
      } else {
        setStatus("记住规则失败：" + (res?.error || "未知错误"));
      }
    } catch (e) {
      setStatus("记住规则失败：" + String(e));
    }
  }

  const selectedCount = picked.size;

  return (
    <div className="app">
      <header className="topbar">
        <div className="logo-wrap" aria-hidden>
          <img className="logo" src={logoPixel} alt="" />
        </div>
        <div>
          <div className="title">胖墩消消乐</div>
          <div className="subtitle">强力卸载 · 缓存清理 · 大文件发现</div>
        </div>
        <div className="grow" />
        <Button type="default" ghost onClick={() => api.openLog()}>
          打开日志
        </Button>
        <Button type="default" ghost onClick={() => api.openBackups()}>
          备份目录
        </Button>
        <Button type="default" ghost onClick={() => api.openRules()}>
          规则文件
        </Button>
      </header>

      <div className="tabbar">
        <button className={activeTab === "uninstall" ? "active" : ""} onClick={() => setActiveTab("uninstall")}>
          程序卸载
        </button>
        <button className={activeTab === "cleanup" ? "active" : ""} onClick={() => setActiveTab("cleanup")}>
          空间清理 / 大文件
        </button>
      </div>

      {activeTab === "uninstall" ? (
        <>
          <div className="toolbar">
            <div className="search">
              <span>🔍</span>
              <input
                placeholder="搜索程序名 / 发行商 / 安装位置…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <Button type="primary" loading={scanning} onClick={doScan}>
              扫描
            </Button>
            <Button type="default" onClick={() => openConfirm(false, true)} disabled={busy || selectedCount === 0}>
              预览 {selectedCount > 0 ? `(${selectedCount})` : ""}
            </Button>
            <Button type="primary" onClick={() => openConfirm(false)} disabled={busy || selectedCount === 0}>
              卸载所选 {selectedCount > 0 ? `(${selectedCount})` : ""}
            </Button>
            <Button type="dashed" danger onClick={() => openConfirm(true)} disabled={busy || selectedCount === 0}>
              仅强力清理
            </Button>
            <Button type="default" ghost onClick={learnSelected} disabled={busy || selectedCount !== 1}>
              记住为规则
            </Button>
          </div>

          <div className="options">
            <label>
              <Switch size="small" checked={optOfficial} onChange={setOptOfficial} /> 先尝试官方卸载
            </label>
            <label>
              <Switch size="small" checked={optClean} onChange={setOptClean} /> 卸载后清理残留
            </label>
            <label>
              <Switch size="small" checked={optBackup} onChange={setOptBackup} /> 删除前备份注册表
            </label>
          </div>

          <div className="main">
            <section className="panel list">
              <h3>
                已安装程序 <span className="badge">{filtered.length}</span>
                {selectedCount > 0 && <span className="badge">已选 {selectedCount}</span>}
              </h3>
              <AppList apps={filtered} picked={picked} onToggle={toggle} />
            </section>

            <section className="panel logs">
              <h3>运行日志</h3>
              <LogPanel lines={logs} />
            </section>
          </div>
        </>
      ) : (
        <div className="main">
          <DiskCleanupPanel
            busy={busy}
            setBusy={setBusy}
            setStatus={setStatus}
            clearLogs={() => setLogs([])}
          />
          <section className="panel logs">
            <h3>运行日志</h3>
            <LogPanel lines={logs} />
          </section>
        </div>
      )}

      <footer className="statusbar">
        <span className={"dot" + (busy ? " busy" : "")} />
        <span>{status}</span>
        {api.isMock() && <span>· 预览模式（未连接后端，使用示例数据）</span>}
      </footer>

      <ConfirmModal
        open={modalOpen}
        loading={busy}
        forceOnly={forceOnly}
        previewOnly={previewOnly}
        previews={previews}
        onCancel={() => !busy && setModalOpen(false)}
        onConfirm={confirmUninstall}
      />
    </div>
  );
}
