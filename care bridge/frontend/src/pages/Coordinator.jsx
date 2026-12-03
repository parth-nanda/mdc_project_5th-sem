import { useEffect, useRef, useState } from "react";
import { Avatar, StatusPill } from "../components/common";
import { formatDate } from "../lib";

const QUESTIONS = ["meds", "appt", "recovery", "urgent", "report"];
const PAGE_FOR = { meds: "Medicines", appt: "Follow-ups", recovery: "Recovery", urgent: null, report: "Documents" };
const NAV_KEY = { Medicines: "nav.medicines", "Follow-ups": "nav.followups", Recovery: "nav.recovery", Documents: "nav.documents" };

export default function Coordinator({ app }) {
  const { t, lang, user, patient, medicines, followups, recovery, documents, agents, go } = app;
  const isPatient = user.role !== "caregiver";
  const name = (patient?.name || user.name || "").split(" ")[0];

  const [thread, setThread] = useState([{ from: "bot", kind: "hello" }]);
  const logRef = useRef(null);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [thread]);

  // ---------- numbers shown on top ----------
  const taken = medicines.filter((m) => m.taken).length;
  const pendingMeds = medicines.filter((m) => !m.taken);
  const todayIso = new Date().toISOString().slice(0, 10);
  const pendingFu = followups.filter((f) => !f.completed);
  const nextAppt = [...pendingFu].sort((a, b) => {
    const da = a.date && a.date >= todayIso ? a.date : "9999";
    const db = b.date && b.date >= todayIso ? b.date : "9999";
    return da.localeCompare(db);
  })[0];
  const latestRec = [...recovery].sort((a, b) => String(b.date).localeCompare(String(a.date)))[0];

  // ---------- answers (built at render time so language changes apply instantly) ----------
  function answer(kind) {
    if (kind === "hello") return { lines: [t("chat.hello", { name }), t("chat.pick")] };

    if (kind === "meds") {
      if (medicines.length === 0) return { lines: [t("chat.noMeds")], page: "Documents" };
      const label = (m) => [m.name, m.dosage].filter(Boolean).join(" ");
      const lines = [];
      if (pendingMeds.length === 0) lines.push(t("chat.medsDone"));
      else lines.push(t("chat.medsPending", { n: pendingMeds.length }), ...pendingMeds.map((m) => `💊 ${label(m)} — ${m[`schedule_${lang}`] || m.schedule || ""}`));
      if (taken > 0) lines.push(t("chat.medsTaken", { list: medicines.filter((m) => m.taken).map((m) => m.name).join(", ") }));
      return { lines, page: pendingMeds.length ? "Medicines" : null };
    }

    if (kind === "appt") {
      if (followups.length === 0) return { lines: [t("chat.noAppt")], page: "Documents" };
      if (!nextAppt) return { lines: [t("fu.complete")] };
      return {
        lines: [nextAppt.date
          ? t("chat.nextAppt", { title: nextAppt.title, date: formatDate(nextAppt.date, lang) })
          : t("chat.apptNoDate", { title: nextAppt.title })],
        page: "Follow-ups",
      };
    }

    if (kind === "recovery") {
      const lines = [t(`rec.${agents.recovery}`)];
      if (latestRec) lines.push(t("chat.recoveryLatest", { pain: latestRec.pain ?? "–", energy: latestRec.energy ?? "–" }));
      return { lines, page: "Recovery" };
    }

    if (kind === "urgent") {
      const lines = agents.alerts.length
        ? agents.alerts.map((code) => `⚠️ ${t(`alert.${code}`)}`)
        : [`✓ ${t("care.stable")}`];
      lines.push(t("chat.emergency"));
      return { lines, danger: agents.alerts.length > 0 };
    }

    // report
    if (documents.length === 0) return { lines: [t("chat.noReport")], page: "Documents" };
    return { lines: [t("chat.reportLatest", { name: documents[0].filename })], page: "Documents" };
  }

  function ask(kind) {
    setThread((list) => [...list, { from: "user", kind }, { from: "bot", kind }]);
  }

  // ---------- agent rows ----------
  const rows = [
    { key: "recovery", icon: "♥", title: t("coord.recoveryAgent"), status: agents.recovery, msg: t(`rec.${agents.recovery}`), page: "Recovery" },
    { key: "medication", icon: "💊", title: t("coord.medicationAgent"), status: agents.medication, msg: t(`med.${agents.medication}`), page: "Medicines" },
    { key: "followups", icon: "📅", title: t("coord.followupAgent"), status: agents.followups, msg: t(`fu.${agents.followups}`), page: "Follow-ups" },
    { key: "main", icon: "✦", title: t("coord.coordinator"), status: agents.overall, msg: t(`care.${agents.overall}`), page: null },
  ];

  const metrics = [
    { icon: "💊", label: t("coord.metricMeds"), value: medicines.length ? `${taken}/${medicines.length}` : "–" },
    { icon: "📅", label: t("coord.metricAppt"), value: nextAppt?.date ? formatDate(nextAppt.date, lang) : "–" },
    { icon: "♥", label: t("coord.metricPain"), value: latestRec?.pain != null ? `${latestRec.pain}/10` : "–" },
  ];

  return (
    <div className="content coord">
      {/* ---------- top summary ---------- */}
      <section className={`coord-hero ${agents.overall === "attention" ? "is-attention" : ""}`}>
        <div className="coord-hero-main">
          <Avatar name={patient?.name || user.name} size="lg" />
          <div>
            <p className="hero-label">✦ {t("coord.coordinator")}</p>
            <h2>{t("coord.hello", { name })}</h2>
            <p>{t(`care.${agents.overall}`)}</p>
            {agents.alerts.length > 0 && (
              <ul className="coord-alerts">
                {agents.alerts.map((code) => <li key={code}>⚠️ {t(`alert.${code}`)}</li>)}
              </ul>
            )}
          </div>
        </div>
        <div className="coord-metrics">
          {metrics.map((m) => (
            <div className="coord-metric" key={m.label}>
              <span aria-hidden="true">{m.icon}</span>
              <strong>{m.value}</strong>
              <small>{m.label}</small>
            </div>
          ))}
        </div>
      </section>

      <div className="coord-layout">
        {/* ---------- assistant chat ---------- */}
        <section className="panel coord-chat">
          <div className="panel-header">
            <div>
              <h3>{t("coord.chatTitle")}</h3>
              <p>{t("coord.chatSub")}</p>
            </div>
          </div>

          <div className="chat-log" ref={logRef} aria-live="polite">
            {thread.map((msg, i) => {
              if (msg.from === "user") {
                return <div className="bubble bubble-user" key={i}>{t(`chat.q.${msg.kind}`)}</div>;
              }
              const a = answer(msg.kind);
              return (
                <div className={`bubble bubble-bot ${a.danger ? "bubble-danger" : ""}`} key={i}>
                  {a.lines.map((line, n) => <p key={n}>{line}</p>)}
                  {a.page && isPatient && (
                    <button type="button" className="btn btn-outline chat-action" onClick={() => go(a.page)}>
                      {t("coord.open")}: {t(NAV_KEY[a.page])}
                    </button>
                  )}
                </div>
              );
            })}
          </div>

          <div className="chat-chips">
            {QUESTIONS.filter((q) => isPatient || PAGE_FOR[q] !== "Documents").map((q) => (
              <button type="button" className="chip" key={q} onClick={() => ask(q)}>
                {t(`chat.q.${q}`)}
              </button>
            ))}
          </div>
          <p className="fine-print">{t("care.disclaimer")}</p>
        </section>

        {/* ---------- agents ---------- */}
        <aside className="panel coord-agents">
          <div className="panel-header">
            <div>
              <h3>{t("coord.agentsTitle")}</h3>
              <p>{t("coord.agentsSub")}</p>
            </div>
          </div>

          <ol className="agent-timeline">
            {rows.map((row) => (
              <li className={`agent-row tone-${row.status}`} key={row.key}>
                <span className="agent-dot" aria-hidden="true">{row.icon}</span>
                <div className="agent-body">
                  <div className="agent-line">
                    <strong>{row.title}</strong>
                    <StatusPill status={row.status} label={t(`status.${row.status}`)} />
                  </div>
                  <p>{row.msg}</p>
                  {row.page && isPatient && (
                    <button type="button" className="btn-link" onClick={() => go(row.page)}>
                      {t("coord.open")} →
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </div>
  );
}
