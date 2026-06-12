import { Button, Modal } from "animal-island-ui";
import type { PreviewItem } from "../types";

interface Props {
  open: boolean;
  loading: boolean;
  forceOnly: boolean;
  previewOnly: boolean;
  previews: PreviewItem[];
  onCancel: () => void;
  onConfirm: () => void;
}

export default function ConfirmModal({ open, loading, forceOnly, previewOnly, previews, onCancel, onConfirm }: Props) {
  return (
    <Modal
      open={open}
      title={previewOnly ? "卸载预览（仅查看，不会删除）" : "确认卸载"}
      typewriter={false}
      maskClosable={!loading}
      onClose={onCancel}
      footer={null}
    >
      <div className="warn-box">
        {previewOnly ? (
          <>👀 这是<strong>预览</strong>：下面列出"如果卸载会删除哪些目录与注册表项"，
          点「预览」<strong>不会</strong>做任何删除。确认无误后，回到主界面点「卸载所选」才会真正执行。</>
        ) : (
          <>⚠️ 强力清理会<strong>直接删除</strong>下列目录与注册表项，且<strong>无法从回收站恢复</strong>。
          删除前已对受保护的系统路径做拦截，并自动备份注册表分支。请确认无误后再继续。</>
        )}
      </div>

      {previews.length === 0 && <div className="muted">正在生成预览…</div>}

      {previews.map((p, idx) => (
        <div className="preview-block" key={idx}>
          <div className="pname">
            {p.name}
            {p.has_official ? (
              <span className="tag official">有官方卸载</span>
            ) : (
              <span className="tag noofficial">无官方卸载</span>
            )}
          </div>

          {!forceOnly && (
            <div className="muted">① 先尝试官方卸载{p.has_official ? "" : "（无，直接强力清理）"}</div>
          )}

          {p.official_uninstallers && p.official_uninstallers.length > 0 && (
            <div className="muted">官方卸载脚本：{p.official_uninstallers.join("、")}</div>
          )}

          {p.processes.length > 0 && (
            <div>将结束进程：{p.processes.map((x) => x.name).join("、")}</div>
          )}
          {p.services.length > 0 && <div>将删除服务：{p.services.join("、")}</div>}
          {p.launch_plists && p.launch_plists.length > 0 && (
            <>
              <div className="muted">将卸载启动项：</div>
              <ul>
                {p.launch_plists.map((d, i) => (
                  <li key={i} className="muted">{d}</li>
                ))}
              </ul>
            </>
          )}

          {p.will_delete.length > 0 ? (
            <>
              <div className="danger">将删除目录：</div>
              <ul>
                {p.will_delete.map((d, i) => (
                  <li key={i} className="danger">{d}</li>
                ))}
              </ul>
            </>
          ) : (
            <div className="muted">未探测到可删除的安装/数据目录（可能已删或路径未知）。</div>
          )}

          {p.reg_path && (
            <div className="muted">
              {p.reg_path.startsWith("macOS") ? p.reg_path : `将删除注册表：${p.reg_path}`}
            </div>
          )}

          {p.manual_checks && p.manual_checks.length > 0 && (
            <>
              <div className="muted">需要手动确认：</div>
              <ul>
                {p.manual_checks.map((d, i) => (
                  <li key={i} className="muted">{d}</li>
                ))}
              </ul>
            </>
          )}

          {p.blocked.length > 0 && (
            <>
              <div className="muted">已拦截（受保护，不删）：</div>
              <ul>
                {p.blocked.map((d, i) => (
                  <li key={i} className="muted">{d}</li>
                ))}
              </ul>
            </>
          )}

          {!p.has_psutil && (
            <div className="muted">提示：未安装 psutil，进程/服务探测能力有限。</div>
          )}
        </div>
      ))}

      <div className="modal-actions">
        <Button type="default" onClick={onCancel} disabled={loading}>
          {previewOnly ? "关闭" : "取消"}
        </Button>
        {!previewOnly && (
          <Button type="primary" danger loading={loading} onClick={onConfirm}>
            {loading ? "卸载中…" : "确认卸载"}
          </Button>
        )}
      </div>
    </Modal>
  );
}
