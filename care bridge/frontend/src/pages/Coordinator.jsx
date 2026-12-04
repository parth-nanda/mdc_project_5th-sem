import { useState } from "react";
import { Avatar, Panel, StatusPill } from "../components/common";
import { formatDate, localTodayIso } from "../lib";
import {
  ActivityIcon,
  AlertTriangleIcon,
  ArrowRightIcon,
  CalendarIcon,
  HeartPulseIcon,
  PillIcon,
} from "../components/Icons";

const TOPICS = ["meds", "appt", "recovery", "urgent", "report"];
const PAGE_FOR = {
  meds: "Medicines",
  appt: "Follow-ups",
  recovery: "Recovery",
  urgent: null,
  report: "Documents",
};
const NAV_KEY = {
  Medicines: "nav.medicines",
  "Follow-ups": "nav.followups",
  Recovery: "nav.recovery",
  Documents: "nav.documents",
};

export default function Coordinator({ app }) {
  const { t, lang, user, patient, medicines, followups, recovery, documents, agents, go } = app;
  const isPatient = user.role !== "caregiver";
  const name = patient?.name || user.name || "";

  const [activeTopic, setActiveTopic] = useState("meds");

  const taken = medicines.filter((m) => m.taken).length;
  const pendingMeds = medicines.filter((m) => !m.taken);
  const todayIso = localTodayIso();
  const pendingFu = followups.filter((f) => !f.completed);
  const nextAppt = [...pendingFu].sort((a, b) => {
    const da = a.date && a.date >= todayIso ? a.date : "9999";
    const db = b.date && b.date >= todayIso ? b.date : "9999";
    return da.localeCompare(db);
  })[0];
  const latestRec = [...recovery].sort((a, b) => String(b.date).localeCompare(String(a.date)))[0];

  function buildTopicDetails(kind) {
    if (kind === "meds") {
      if (medicines.length === 0) return { lines: [t("chat.noMeds")], page: "Documents" };
      const label = (m) => [m.name, m.dosage].filter(Boolean).join(" ");
      const lines = [];
      if (pendingMeds.length === 0) {
        lines.push(t("chat.medsDone"));
      } else {
        lines.push(
          t("chat.medsPending", { n: pendingMeds.length }),
          ...pendingMeds.map(
            (m) => `${label(m)}${(m[`schedule_${lang}`] || m.schedule) ? ` — ${m[`schedule_${lang}`] || m.schedule}` : ""}`
          )
        );
      }
      if (taken > 0) {
        lines.push(
          t("chat.medsTaken", {
            list: medicines
              .filter((m) => m.taken)
              .map((m) => m.name)
              .join(", "),
          })
        );
      }
      return { lines, page: pendingMeds.length ? "Medicines" : null };
    }

    if (kind === "appt") {
      if (followups.length === 0) return { lines: [t("chat.noAppt")], page: "Documents" };
      if (!nextAppt) return { lines: [t("fu.complete")] };
      return {
        lines: [
          nextAppt.date
            ? t("chat.nextAppt", { title: nextAppt.title, date: formatDate(nextAppt.date, lang) })
            : t("chat.apptNoDate", { title: nextAppt.title }),
        ],
        page: "Follow-ups",
      };
    }

    if (kind === "recovery") {
      const lines = [t(`rec.${agents.recovery}`)];
      if (latestRec) {
        lines.push(
          t("chat.recoveryLatest", {
            pain: latestRec.pain ?? "–",
            energy: latestRec.energy ?? "–",
          })
        );
      }
      return { lines, page: "Recovery" };
    }

    if (kind === "urgent") {
      const lines = agents.alerts.length
        ? agents.alerts.map((code) => t(`alert.${code}`))
        : [t("care.stable")];
      lines.push(t("chat.emergency"));
      return { lines, danger: agents.alerts.length > 0 };
    }

    if (documents.length === 0) return { lines: [t("chat.noReport")], page: "Documents" };
    return { lines: [t("chat.reportLatest", { name: documents[0].filename })], page: "Documents" };
  }

  const rows = [
    {
      key: "recovery",
      icon: <HeartPulseIcon size={18} />,
      title: t("coord.recoveryAgent"),
      status: agents.recovery,
      msg: t(`rec.${agents.recovery}`),
      page: "Recovery",
    },
    {
      key: "medication",
      icon: <PillIcon size={18} />,
      title: t("coord.medicationAgent"),
      status: agents.medication,
      msg: t(`med.${agents.medication}`),
      page: "Medicines",
    },
    {
      key: "followups",
      icon: <CalendarIcon size={18} />,
      title: t("coord.followupAgent"),
      status: agents.followups,
      msg: t(`fu.${agents.followups}`),
      page: "Follow-ups",
    },
    {
      key: "main",
      icon: <ActivityIcon size={18} />,
      title: t("coord.coordinator"),
      status: agents.overall,
      msg: t(`care.${agents.overall}`),
      page: null,
    },
  ];

  const metrics = [
    {
      icon: <PillIcon size={16} />,
      label: t("coord.metricMeds"),
      value: medicines.length ? `${taken}/${medicines.length}` : "–",
    },
    {
      icon: <CalendarIcon size={16} />,
      label: t("coord.metricAppt"),
      value: nextAppt?.date ? formatDate(nextAppt.date, lang) : "–",
    },
    {
      icon: <HeartPulseIcon size={16} />,
      label: t("coord.metricPain"),
      value: latestRec?.pain != null ? `${latestRec.pain}/10` : "–",
    },
  ];

  const activeDetails = buildTopicDetails(activeTopic);

  return (
    <div className="content coord">
      <div className="page-title">
        <p>{t("coord.subtitle")}</p>
      </div>

      {/* ---------- clinical summary header ---------- */}
      <section className={`coord-hero ${agents.overall === "attention" ? "is-attention" : ""}`}>
        <div className="coord-hero-main">
          <Avatar name={name} size="lg" />
          <div>
            <p className="hero-label">{t("coord.coordinator").toUpperCase()}</p>
            <h2>{t("coord.hello", { name })}</h2>
            <p>{t(`care.${agents.overall}`)}</p>
            {agents.alerts.length > 0 && (
              <ul className="coord-alerts">
                {agents.alerts.map((code) => (
                  <li key={code}>
                    <AlertTriangleIcon size={14} className="inline-icon" />
                    <span>{t(`alert.${code}`)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
        <div className="coord-metrics">
          {metrics.map((m) => (
            <div className="coord-metric" key={m.label}>
              <span className="coord-metric-icon" aria-hidden="true">
                {m.icon}
              </span>
              <strong>{m.value}</strong>
              <small>{m.label}</small>
            </div>
          ))}
        </div>
      </section>

      <div className="coord-layout">
        {/* ---------- structured care plan lookup ---------- */}
        <Panel title={t("coord.chatTitle")} subtitle={t("coord.chatSub")}>
          <div className="topic-tabs" role="tablist" aria-label={t("coord.chatTitle")}>
            {TOPICS.filter((q) => isPatient || PAGE_FOR[q] !== "Documents").map((q) => (
              <button
                key={q}
                type="button"
                role="tab"
                aria-selected={activeTopic === q}
                className={activeTopic === q ? "topic-tab active" : "topic-tab"}
                onClick={() => setActiveTopic(q)}
              >
                {t(`chat.q.${q}`)}
              </button>
            ))}
          </div>

          <div
            className={`topic-detail-card ${activeDetails.danger ? "topic-detail-danger" : ""}`}
            role="tabpanel"
          >
            <h4>{t(`chat.q.${activeTopic}`)}</h4>
            <ul className="topic-detail-list">
              {activeDetails.lines.map((line, idx) => (
                <li key={idx}>{line}</li>
              ))}
            </ul>
            {activeDetails.page && isPatient && (
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => go(activeDetails.page)}
              >
                <span>
                  {t("coord.open")}: {t(NAV_KEY[activeDetails.page])}
                </span>
                <ArrowRightIcon size={15} />
              </button>
            )}
          </div>

          <p className="fine-print">{t("care.disclaimer")}</p>
        </Panel>

        {/* ---------- agent pipeline ---------- */}
        <Panel title={t("coord.agentsTitle")} subtitle={t("coord.agentsSub")}>
          <ol className="agent-timeline">
            {rows.map((row) => (
              <li className={`agent-row tone-${row.status}`} key={row.key}>
                <span className="agent-dot" aria-hidden="true">
                  {row.icon}
                </span>
                <div className="agent-body">
                  <div className="agent-line">
                    <strong>{row.title}</strong>
                    <StatusPill status={row.status} label={t(`status.${row.status}`)} />
                  </div>
                  <p>{row.msg}</p>
                  {row.page && isPatient && (
                    <button type="button" className="btn-link" onClick={() => go(row.page)}>
                      <span>{t("coord.open")}</span>
                      <ArrowRightIcon size={13} />
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </Panel>
      </div>
    </div>
  );
}
