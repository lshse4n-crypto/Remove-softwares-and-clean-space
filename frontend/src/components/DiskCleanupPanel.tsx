import { useEffect, useMemo, useState } from "react";
import { Button } from "animal-island-ui";
import { api } from "../api";
import type { DiskCleanupCategory, DiskCleanupPreview } from "../types";
import DiskCleanupModal from "./DiskCleanupModal";
import LargeFilePanel from "./LargeFilePanel";

function formatBytes(bytes: number) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let idx = 0;
  while (value >= 1024 && idx < units.length - 1) {
    value /= 1024;
    idx += 1;
  }
  return `${value.toFixed(value >= 10 || idx === 0 ? 0 : 1)} ${units[idx]}`;
}

interface Props {
  busy: boolean;
  setBusy: (busy: boolean) => void;
  setStatus: (status: string) => void;
  clearLogs: () => void;
}

export default function DiskCleanupPanel({ busy, setBusy, setStatus, clearLogs }: Props) {
  const [categories, setCategories] = useState<DiskCleanupCategory[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [scanning, setScanning] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [previewOnly, setPreviewOnly] = useState(false);
  const [previews, setPreviews] = useState<DiskCleanupPreview[]>([]);
  const [cleanupMode, setCleanupMode] = useState<"cache" | "large">("cache");

  async function scanDisk() {
    setScanning(true);
    setStatus("正在扫描可清理空间…");
    try {
      const list = await api.scanDisk();
      setCategories(list);
      setStatus(`空间扫描完成，发现 ${formatBytes(list.reduce((sum, c) => sum + c.size_bytes, 0))} 可清理项`);
    } catch (e) {
      setStatus("空间扫描失败：" + String(e));
    } finally {
      setScanning(false);
    }
  }

  useEffect(() => {
    scanDisk();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectedTotal = useMemo(
    () => categories.filter((c) => picked.has(c.id)).reduce((sum, c) => sum + c.size_bytes, 0),
    [categories, picked]
  );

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

  async function openPreview(asPreviewOnly: boolean) {
    if (picked.size === 0) {
      setStatus("请先勾选要清理的类别");
      return;
    }
    setPreviewOnly(asPreviewOnly);
    setPreviews([]);
    setModalOpen(true);
    const pv = await api.previewDisk([...picked]);
    setPreviews(pv);
  }

  async function confirmClean() {
    const ids = [...picked];
    setBusy(true);
    clearLogs();
    setStatus("正在清理空间…");
    const res = await api.cleanDisk(ids);
    if (!res?.ok) {
      setBusy(false);
      setStatus("无法开始清理：" + (res?.error || "未知错误"));
      return;
    }
    setModalOpen(false);
  }

  return (
    <>
      <section className="panel cleanup-panel">
        <div className="subtabbar">
          <button className={cleanupMode === "cache" ? "active" : ""} onClick={() => setCleanupMode("cache")}>
            缓存清理
          </button>
          <button className={cleanupMode === "large" ? "active" : ""} onClick={() => setCleanupMode("large")}>
            大文件发现
          </button>
        </div>

        {cleanupMode === "cache" ? (
          <>
        <div className="cleanup-head">
          <div>
            <h3>
              空间清理 <span className="badge">{formatBytes(categories.reduce((sum, c) => sum + c.size_bytes, 0))}</span>
              {picked.size > 0 && <span className="badge">已选 {formatBytes(selectedTotal)}</span>}
            </h3>
            <div className="muted">只扫描白名单缓存/临时目录，执行前会先预览路径。</div>
          </div>
          <div className="cleanup-actions">
            <Button type="primary" loading={scanning} onClick={scanDisk} disabled={busy}>
              扫描空间
            </Button>
            <Button type="default" onClick={() => openPreview(true)} disabled={busy || picked.size === 0}>
              预览 {picked.size > 0 ? `(${picked.size})` : ""}
            </Button>
            <Button type="primary" danger onClick={() => openPreview(false)} disabled={busy || picked.size === 0}>
              清理所选 {picked.size > 0 ? `(${picked.size})` : ""}
            </Button>
          </div>
        </div>

        <div className="cleanup-list">
          {categories.map((item) => (
            <div className={"cleanup-row" + (picked.has(item.id) ? " picked" : "")} key={item.id} onClick={() => toggle(item.id)}>
              <div className="check">{picked.has(item.id) ? "✓" : ""}</div>
              <div className="info">
                <div className="name">
                  {item.label}
                  <span className={item.risk === "中" ? "tag noofficial" : "tag official"}>风险 {item.risk}</span>
                </div>
                <div className="meta">{item.description}</div>
                <div className="meta">项目 {item.item_count} 个{item.truncated ? " · 预览仅显示部分路径" : ""}</div>
              </div>
              <div className="size">{formatBytes(item.size_bytes)}</div>
            </div>
          ))}
          {categories.length === 0 && !scanning && <div className="muted empty">还没有扫描结果。</div>}
        </div>
          </>
        ) : (
          <LargeFilePanel busy={busy} setBusy={setBusy} setStatus={setStatus} clearLogs={clearLogs} />
        )}
      </section>

      <DiskCleanupModal
        open={modalOpen}
        loading={busy}
        previewOnly={previewOnly}
        previews={previews}
        onCancel={() => !busy && setModalOpen(false)}
        onConfirm={confirmClean}
      />
    </>
  );
}
