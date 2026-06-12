import { Button, Modal } from "animal-island-ui";
import type { LargeFilePreview } from "../types";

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
  open: boolean;
  loading: boolean;
  preview: LargeFilePreview | null;
  mode: "recycle" | "permanent";
  onModeChange: (mode: "recycle" | "permanent") => void;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function LargeFileConfirmModal({ open, loading, preview, mode, onModeChange, onCancel, onConfirm }: Props) {
  const files = preview?.files || [];

  return (
    <Modal
      open={open}
      title="确认清理大文件"
      typewriter={false}
      maskClosable={!loading}
      onClose={onCancel}
      footer={null}
    >
      <div className="warn-box">
        {mode === "recycle" ? (
          <>默认会把选中的大文件移动到回收站。请确认这些是你不再需要的下载、压缩包、视频或镜像文件。</>
        ) : (
          <>永久删除不会进入回收站，无法直接恢复。仅在你非常确认时使用。</>
        )}
      </div>

      <div className="large-mode">
        <label>
          <input type="radio" checked={mode === "recycle"} onChange={() => onModeChange("recycle")} />
          删除到回收站（推荐）
        </label>
        <label>
          <input type="radio" checked={mode === "permanent"} onChange={() => onModeChange("permanent")} />
          永久删除
        </label>
      </div>

      {!preview && <div className="muted">正在生成预览…</div>}
      {preview && <div className="cleanup-total">将处理 {files.length} 个文件，合计 {formatBytes(preview.total_bytes)}</div>}

      {files.map((file) => (
        <div className="preview-block" key={file.path}>
          <div className="pname">
            {file.name}
            <span className="tag official">{file.type}</span>
          </div>
          <div>大小：{formatBytes(file.size_bytes)} · 修改时间：{file.modified || "未知"}</div>
          <div className="danger">{file.path}</div>
        </div>
      ))}

      {preview?.blocked.length ? (
        <div className="preview-block">
          <div className="muted">已拦截（不处理）：</div>
          <ul>
            {preview.blocked.map((item, idx) => (
              <li key={idx} className="muted">{item.path}：{item.reason}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="modal-actions">
        <Button type="default" onClick={onCancel} disabled={loading}>
          取消
        </Button>
        <Button type="primary" danger loading={loading} onClick={onConfirm} disabled={!preview || files.length === 0}>
          {loading ? "删除中…" : mode === "recycle" ? "确认移入回收站" : "确认永久删除"}
        </Button>
      </div>
    </Modal>
  );
}
