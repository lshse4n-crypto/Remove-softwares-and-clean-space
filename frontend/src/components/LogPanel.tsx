import { useEffect, useRef } from "react";

interface Props {
  lines: string[];
}

function lineClass(line: string): string {
  if (line.includes("[拒绝]") || line.includes("失败") || line.includes("[错误]")) return "log-line bad";
  if (line.includes("超时") || line.includes("建议重启") || line.includes("跳过")) return "log-line warn";
  return "log-line";
}

export default function LogPanel({ lines }: Props) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [lines]);

  return (
    <div className="log-scroll" ref={ref}>
      {lines.length === 0 ? (
        <span style={{ opacity: 0.6 }}>这里会实时显示卸载过程日志…</span>
      ) : (
        lines.map((l, i) => (
          <div key={i} className={lineClass(l)}>
            {l}
          </div>
        ))
      )}
    </div>
  );
}
