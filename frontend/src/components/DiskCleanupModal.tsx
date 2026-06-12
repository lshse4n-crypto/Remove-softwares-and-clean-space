import { Button, Modal } from "animal-island-ui";
import type { DiskCleanupPreview } from "../types";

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
  previewOnly: boolean;
  previews: DiskCleanupPreview[];
  onCancel: () => void;
  onConfirm: () => void;
}

export default function DiskCleanupModal({ open, loading, previewOnly, previews, onCancel, onConfirm }: Props) {
  const total = previews.reduce((sum, item) => sum + item.size_bytes, 0);

  return (
    <Modal
      open={open}
      title={previewOnly ? "空间清理预览（仅查看，不会删除）" : "确认空间清理"}
      typewriter={false}
      maskClosable={!loading}
      onClose={onCancel}
      footer={null}
    >
      <div className="warn-box">
        {previewOnly ? (
          <>这是预览：下面列出各类别将清理的路径、文件数量和预计释放空间，关闭后不会做任何删除。</>
        ) : (
          <>空间清理会直接删除下列缓存/临时文件，且无法从回收站恢复。请确认路径属于缓存目录后再继续。</>
        )}
      </div>

      {previews.length === 0 && <div className="muted">正在生成预览…</div>}
      {previews.length > 0 && <div className="cleanup-total">预计释放：{formatBytes(total)}</div>}

      {previews.map((item) => (
        <div className="preview-block" key={item.id}>
          <div className="pname">
            {item.label}
            <span className={item.risk === "中" ? "tag noofficial" : "tag official"}>风险 {item.risk}</span>
          </div>
          <div className="muted">{item.description}</div>
          <div>预计释放：{formatBytes(item.size_bytes)} · 项目 {item.item_count} 个</div>

          {item.paths.length > 0 ? (
            <>
              <div className="danger">将清理：</div>
              <ul>
                {item.paths.map((path, idx) => (
                  <li key={idx} className="danger">{path}</li>
                ))}
              </ul>
              {item.truncated && <div className="muted">仅显示前 {item.paths.length} 项，实际清理项更多。</div>}
            </>
          ) : (
            <div className="muted">没有发现可清理项目。</div>
          )}

          {item.blocked.length > 0 && (
            <>
              <div className="muted">已拦截（受保护，不删）：</div>
              <ul>
                {item.blocked.map((path, idx) => (
                  <li key={idx} className="muted">{path}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      ))}

      <div className="modal-actions">
        <Button type="default" onClick={onCancel} disabled={loading}>
          {previewOnly ? "关闭" : "取消"}
        </Button>
        {!previewOnly && (
          <Button type="primary" danger loading={loading} onClick={onConfirm}>
            {loading ? "清理中…" : "确认清理"}
          </Button>
        )}
      </div>
    </Modal>
  );
}
