import { useEffect, useMemo, useState } from "react";
import { Button } from "animal-island-ui";
import { api } from "../api";
import type { LargeFileItem, LargeFilePreview, LargeFileRoot, LargeFileScanResult } from "../types";
import LargeFileConfirmModal from "./LargeFileConfirmModal";

const THRESHOLDS = [
  { label: "50 MB", value: 50 * 1024 * 1024 },
  { label: "100 MB", value: 100 * 1024 * 1024 },
  { label: "500 MB", value: 500 * 1024 * 1024 },
  { label: "1 GB", value: 1024 * 1024 * 1024 },
];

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

export default function LargeFilePanel({ busy, setBusy, setStatus, clearLogs }: Props) {
  const [roots, setRoots] = useState<{ common: LargeFileRoot[]; drives: LargeFileRoot[] }>({ common: [], drives: [] });
  const [pickedRoots, setPickedRoots] = useState<Set<string>>(new Set(["downloads"]));
  const [customPath, setCustomPath] = useState("");
  const [minSize, setMinSize] = useState(100 * 1024 * 1024);
  const [topN, setTopN] = useState(100);
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<LargeFileScanResult | null>(null);
  const [pickedFiles, setPickedFiles] = useState<Set<string>>(new Set());
  const [typeFilter, setTypeFilter] = useState("全部");
  const [modalOpen, setModalOpen] = useState(false);
  const [preview, setPreview] = useState<LargeFilePreview | null>(null);
  const [deleteMode, setDeleteMode] = useState<"recycle" | "permanent">("recycle");

  useEffect(() => {
    api.largeFileRoots().then(setRoots).catch(() => setRoots({ common: [], drives: [] }));
  }, []);

  const files = useMemo(() => {
    const all = result?.files || [];
    return typeFilter === "全部" ? all : all.filter((file) => file.type === typeFilter);
  }, [result, typeFilter]);

  const pickedTotal = useMemo(
    () => (result?.files || []).filter((file) => pickedFiles.has(file.path)).reduce((sum, file) => sum + file.size_bytes, 0),
    [result, pickedFiles]
  );

  function toggleRoot(key: string) {
    setPickedRoots((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  }

  function toggleFile(path: string) {
    setPickedFiles((prev) => {
      const next = new Set(prev);
      if (next.has(path)) {
        next.delete(path);
      } else {
        next.add(path);
      }
      return next;
    });
  }

  async function scan() {
    const scanRoots = [...pickedRoots];
    if (customPath.trim()) scanRoots.push(customPath.trim());
    if (scanRoots.length === 0) {
      setStatus("请先选择扫描范围");
      return;
    }
    setScanning(true);
    setPickedFiles(new Set());
    setTypeFilter("全部");
    setStatus("正在扫描大文件…");
    try {
      const res = await api.scanLargeFiles({ roots: scanRoots, min_size_bytes: minSize, top_n: topN });
      setResult(res);
      setStatus(`大文件扫描完成：找到 ${res.files.length} 个，扫描 ${res.scanned_files} 个文件`);
    } catch (e) {
      setStatus("大文件扫描失败：" + String(e));
    } finally {
      setScanning(false);
    }
  }

  async function openConfirm() {
    if (pickedFiles.size === 0) {
      setStatus("请先勾选要清理的大文件");
      return;
    }
    setPreview(null);
    setModalOpen(true);
    const pv = await api.previewLargeFiles([...pickedFiles]);
    setPreview(pv);
  }

  async function confirmDelete() {
    const paths = [...pickedFiles];
    setBusy(true);
    clearLogs();
    setStatus(deleteMode === "recycle" ? "正在移动到回收站…" : "正在永久删除大文件…");
    const res = await api.deleteLargeFiles(paths, deleteMode);
    if (!res?.ok) {
      setBusy(false);
      setStatus("无法开始删除：" + (res?.error || "未知错误"));
      return;
    }
    setModalOpen(false);
  }

  const rootButtons = [...roots.common, ...roots.drives];

  return (
    <>
      <div className="large-controls">
        <div className="large-section-title">扫描范围</div>
        <div className="large-chips">
          {rootButtons.map((root) => (
            <button key={root.key} className={pickedRoots.has(root.key) ? "active" : ""} onClick={() => toggleRoot(root.key)}>
              {root.label}
            </button>
          ))}
        </div>
        <input
          className="large-path"
          value={customPath}
          onChange={(e) => setCustomPath(e.target.value)}
          placeholder="可选：输入自定义文件夹路径，例如 D:\\素材"
        />

        <div className="large-options">
          <label>
            最小体积
            <select value={minSize} onChange={(e) => setMinSize(Number(e.target.value))}>
              {THRESHOLDS.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
          </label>
          <label>
            Top
            <select value={topN} onChange={(e) => setTopN(Number(e.target.value))}>
              {[50, 100, 200].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </label>
          <Button type="primary" loading={scanning} disabled={busy} onClick={scan}>
            扫描大文件
          </Button>
          <Button type="primary" danger disabled={busy || pickedFiles.size === 0} onClick={openConfirm}>
            清理所选 {pickedFiles.size > 0 ? `(${formatBytes(pickedTotal)})` : ""}
          </Button>
        </div>
      </div>

      {result && (
        <div className="large-summary">
          <span>结果 {result.files.length} 个</span>
          <span>已扫描 {result.scanned_files} 个文件</span>
          {result.blocked_roots.length > 0 && <span>拦截范围 {result.blocked_roots.length} 个</span>}
          {result.errors.length > 0 && <span>读取失败 {result.errors.length} 项</span>}
        </div>
      )}

      {result?.type_stats.length ? (
        <div className="large-chips">
          <button className={typeFilter === "全部" ? "active" : ""} onClick={() => setTypeFilter("全部")}>全部</button>
          {result.type_stats.map((item) => (
            <button key={item.type} className={typeFilter === item.type ? "active" : ""} onClick={() => setTypeFilter(item.type)}>
              {item.type} · {formatBytes(item.size_bytes)}
            </button>
          ))}
        </div>
      ) : null}

      <div className="large-file-list">
        {files.map((file: LargeFileItem) => (
          <div className={"large-file-row" + (pickedFiles.has(file.path) ? " picked" : "")} key={file.path}>
            <div className="check" onClick={() => toggleFile(file.path)}>{pickedFiles.has(file.path) ? "✓" : ""}</div>
            <div className="info" onClick={() => toggleFile(file.path)}>
              <div className="name">
                {file.name}
                <span className="tag official">{file.type}</span>
              </div>
              <div className="meta">{file.path}</div>
              <div className="meta">修改时间：{file.modified || "未知"} · 扩展名：{file.ext}</div>
            </div>
            <div className="large-row-actions">
              <div className="size">{formatBytes(file.size_bytes)}</div>
              <Button type="default" ghost onClick={() => api.openFileLocation(file.path)}>
                位置
              </Button>
            </div>
          </div>
        ))}
        {!result && <div className="muted empty">选择范围后点击“扫描大文件”。默认只扫下载目录，不会自动扫描整个 C 盘。</div>}
        {result && files.length === 0 && <div className="muted empty">没有符合条件的大文件。</div>}
      </div>

      <LargeFileConfirmModal
        open={modalOpen}
        loading={busy}
        preview={preview}
        mode={deleteMode}
        onModeChange={setDeleteMode}
        onCancel={() => !busy && setModalOpen(false)}
        onConfirm={confirmDelete}
      />
    </>
  );
}
