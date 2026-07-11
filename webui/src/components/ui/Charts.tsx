/** Lightweight CSS/SVG charts — no charting lib, themed via tokens. */

export function BarChart({ data, height = 160, valueFmt }: {
  data: { label: string; value: number }[];
  height?: number;
  valueFmt?: (v: number) => string;
}) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div className="flex items-end gap-2" style={{ height }}>
      {data.map((d) => (
        <div key={d.label} className="flex-1 flex flex-col items-center gap-1.5 min-w-0">
          <span className="text-[10.5px] text-faint tnum">{valueFmt ? valueFmt(d.value) : d.value}</span>
          <div className="w-full flex items-end" style={{ height: height - 34 }}>
            <div
              className="w-full bg-primary/85 rounded-t transition-all"
              style={{ height: `${(d.value / max) * 100}%`, minHeight: 2 }}
            />
          </div>
          <span className="text-[10.5px] text-faint truncate w-full text-center" title={d.label}>{d.label}</span>
        </div>
      ))}
    </div>
  );
}

export function Donut({ data, size = 150 }: {
  data: { label: string; value: number; color: string }[];
  size?: number;
}) {
  const total = data.reduce((s, d) => s + d.value, 0) || 1;
  let acc = 0;
  const stops = data.map((d) => {
    const start = (acc / total) * 360;
    acc += d.value;
    const end = (acc / total) * 360;
    return `${d.color} ${start}deg ${end}deg`;
  });
  return (
    <div className="flex items-center gap-5">
      <div
        className="rounded-full flex-shrink-0"
        style={{ width: size, height: size, background: `conic-gradient(${stops.join(",")})` }}
      >
        <div className="w-full h-full rounded-full grid place-content-center" style={{ transform: "scale(.62)", background: "var(--surface)" }}>
          <span className="text-[18px] font-semibold text-ink tnum">{total}</span>
        </div>
      </div>
      <div className="space-y-1.5">
        {data.map((d) => (
          <div key={d.label} className="flex items-center gap-2 text-[12px]">
            <span className="w-2.5 h-2.5 rounded-sm" style={{ background: d.color }} />
            <span className="text-muted">{d.label}</span>
            <span className="text-ink tnum ml-auto pl-3">{d.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function HBars({ data }: { data: { label: string; value: number; color?: string }[] }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div className="space-y-2.5">
      {data.map((d) => (
        <div key={d.label}>
          <div className="flex justify-between text-[12px] mb-1">
            <span className="text-muted">{d.label}</span>
            <span className="text-ink tnum">{d.value}</span>
          </div>
          <div className="h-2 bg-line-2 rounded-full overflow-hidden">
            <div className="h-full rounded-full" style={{ width: `${(d.value / max) * 100}%`, background: d.color ?? "var(--primary)" }} />
          </div>
        </div>
      ))}
    </div>
  );
}
