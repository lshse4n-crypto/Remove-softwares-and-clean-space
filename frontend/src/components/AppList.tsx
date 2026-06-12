import type { AppItem } from "../types";

interface Props {
  apps: AppItem[];
  picked: Set<string>;
  onToggle: (id: string) => void;
}

function sizeText(kb: number): string {
  if (!kb) return "";
  if (kb >= 1024 * 1024) return (kb / 1024 / 1024).toFixed(1) + " GB";
  if (kb >= 1024) return (kb / 1024).toFixed(0) + " MB";
  return kb + " KB";
}

export default function AppList({ apps, picked, onToggle }: Props) {
  if (apps.length === 0) {
    return <div className="list-scroll" style={{ display: "grid", placeItems: "center", color: "var(--aisp-brown-soft)" }}>
      点上面的「扫描」找出已安装的程序吧 🌱
    </div>;
  }
  return (
    <div className="list-scroll">
      {apps.map((app) => {
        const on = picked.has(app.id);
        const meta = [app.publisher, app.version, app.install_location].filter(Boolean).join("  ·  ");
        return (
          <div
            key={app.id}
            className={"app-row" + (on ? " picked" : "")}
            onClick={() => onToggle(app.id)}
          >
            <div className="check">{on ? "✓" : ""}</div>
            <div className="info">
              <div className="name">{app.name}</div>
              <div className="meta">{meta || "（无更多信息）"}</div>
            </div>
            <div className="size">{sizeText(app.estimated_size_kb)}</div>
          </div>
        );
      })}
    </div>
  );
}
