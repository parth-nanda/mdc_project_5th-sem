import { initials } from "../lib";
import { AlertCircleIcon, CheckCircleIcon, CloseIcon, FileTextIcon } from "./Icons";

export function Avatar({ name, size = "md" }) {
  return <div className={`avatar avatar-${size}`}>{initials(name)}</div>;
}

export function Panel({ title, subtitle, action, children, className = "" }) {
  return (
    <section className={`panel ${className}`}>
      {(title || action) && (
        <div className="panel-header">
          <div>
            {title && <h3>{title}</h3>}
            {subtitle && <p>{subtitle}</p>}
          </div>
          {action && <div className="panel-action">{action}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function StatCard({ label, icon, tone = "teal", value, hint }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        <div className={`stat-icon ${tone}`}>{icon}</div>
      </div>
      <h3>{value}</h3>
      <p>{hint}</p>
    </div>
  );
}

export function EmptyState({ icon, title, hint, action }) {
  return (
    <div className="empty-state">
      <div className="empty-icon" aria-hidden="true">
        {icon || <FileTextIcon size={28} />}
      </div>
      <strong>{title}</strong>
      {hint && <p>{hint}</p>}
      {action}
    </div>
  );
}

export function StatusPill({ status, label }) {
  const tone =
    status === "attention" ? "red"
    : status === "improving" || status === "good" || status === "complete" || status === "stable" ? "green"
    : status === "moderate" || status === "pending" || status === "monitoring" ? "amber"
    : "gray";
  return <span className={`pill pill-${tone}`}>{label}</span>;
}

/* Pain chart: real axes, dots and dates, scales cleanly to any width */
export function PainChart({ data, emptyText }) {
  const points = (data || []).filter((item) => item.pain !== null && item.pain !== undefined);

  if (points.length < 2) {
    return <div className="chart-empty">{emptyText}</div>;
  }

  const W = 540, H = 220, left = 34, right = 16, top = 16, bottom = 34;
  const innerW = W - left - right;
  const innerH = H - top - bottom;
  const x = (i) => left + (i / (points.length - 1)) * innerW;
  const y = (v) => top + innerH - (Math.max(0, Math.min(10, v)) / 10) * innerH;
  const line = points.map((p, i) => `${x(i)},${y(p.pain)}`).join(" ");
  const area = `${left},${top + innerH} ${line} ${x(points.length - 1)},${top + innerH}`;
  const step = Math.ceil(points.length / 6);

  return (
    <svg className="pain-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Pain trend chart">
      {[0, 2, 4, 6, 8, 10].map((v) => (
        <g key={v}>
          <line x1={left} x2={W - right} y1={y(v)} y2={y(v)} className="chart-grid" />
          <text x={left - 8} y={y(v) + 4} textAnchor="end" className="chart-axis">{v}</text>
        </g>
      ))}
      <polygon points={area} className="chart-area-fill" />
      <polyline points={line} className="chart-line" />
      {points.map((p, i) => (
        <g key={p.id ?? i}>
          <circle cx={x(i)} cy={y(p.pain)} r="4.5" className="chart-dot" />
          {(i % step === 0 || i === points.length - 1) && (
            <text x={x(i)} y={H - 10} textAnchor="middle" className="chart-axis">
              {String(p.date).slice(5)}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

export function Toasts({ toasts, onClose }) {
  return (
    <div className="toast-host" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.type}`} role="status">
          <span className="toast-icon" aria-hidden="true">
            {toast.type === "error" ? <AlertCircleIcon size={18} /> : <CheckCircleIcon size={18} />}
          </span>
          <div className="toast-msg">{toast.message}</div>
          <button type="button" className="toast-close" onClick={() => onClose(toast.id)} aria-label="Close">
            <CloseIcon size={16} />
          </button>
        </div>
      ))}
    </div>
  );
}
