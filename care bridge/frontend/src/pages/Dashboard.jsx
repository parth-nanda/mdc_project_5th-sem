import { useState } from "react";
import { formatDate, greetingKey, localTodayIso } from "../lib";
import { Panel, StatCard, EmptyState, PainChart, StatusPill } from "../components/common";
import {
  ActivityIcon,
  AlertCircleIcon,
  ArrowRightIcon,
  CalendarIcon,
  CheckCircleIcon,
  CheckIcon,
  ClockIcon,
  FileTextIcon,
  HeartPulseIcon,
  PillIcon,
  UserCheckIcon,
} from "../components/Icons";

export default function Dashboard({ app }) {
  const {
    t,
    lang,
    user,
    patient,
    medicines,
    recovery,
    followups,
    documents,
    agents,
    caregiverRequests,
    authorizedCaregivers,
    approveCaregiver,
    revokeCaregiver,
    go,
    markTaken,
  } = app;

  const [busyMedId, setBusyMedId] = useState(null);
  const [busyReqId, setBusyReqId] = useState(null);

  const name = patient?.name || user.name;
  const taken = medicines.filter((m) => m.taken).length;
  const adherence = medicines.length ? Math.round((taken / medicines.length) * 100) : 0;
  const pending = followups.filter((f) => !f.completed).length;
  const done = followups.length - pending;

  const today = localTodayIso();
  const nextAppt = followups
    .filter((f) => !f.completed && f.date && String(f.date) >= today)
    .sort((a, b) => String(a.date).localeCompare(String(b.date)))[0];

  const alertCode = agents.alerts[0];

  async function handleTake(id) {
    setBusyMedId(id);
    try {
      await markTaken(id);
    } finally {
      setBusyMedId(null);
    }
  }

  async function handleCaregiverAction(actionFn, requestId) {
    setBusyReqId(requestId);
    try {
      await actionFn(requestId);
    } finally {
      setBusyReqId(null);
    }
  }

  return (
    <div className="content">
      {/* ---------- clinical summary banner ---------- */}
      <section className="hero">
        <div className="hero-content">
          <p className="hero-label">{t("dash.journey")}</p>
          <h2>
            {t(greetingKey())}, {name}
          </h2>
          <p className="hero-sub">{t("dash.overview")}</p>
          {nextAppt && (
            <div className="hero-appt">
              <CalendarIcon size={15} />
              <span>
                {t("dash.nextAppt")}: <strong>{formatDate(nextAppt.date, lang)}</strong> ·{" "}
                {nextAppt.title}
              </span>
            </div>
          )}
        </div>
        <div className="hero-status">
          <span className={`status-dot ${agents.recovery === "attention" ? "dot-red" : ""}`} />
          <span>
            {t("dash.recoveryLabel")}: {t(`status.${agents.recovery}`)}
          </span>
        </div>
      </section>

      {/* ---------- pending caregiver requests alert ---------- */}
      {caregiverRequests?.length > 0 && (
        <Panel
          className="panel-amber"
          title={t("access.pendingHeading")}
          subtitle={t("access.subtitle")}
          action={
            <span className="pill pill-amber">
              {t("access.pendingBadge", { n: caregiverRequests.length })}
            </span>
          }
        >
          <div className="task-list">
            {caregiverRequests.map((req) => (
              <div className="task" key={req.request_id}>
                <div className="task-icon-box amber">
                  <UserCheckIcon size={18} />
                </div>
                <div className="task-body">
                  <strong>{req.caregiver_name}</strong>
                  <p>{req.caregiver_email}</p>
                </div>
                <div className="btn-row">
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busyReqId === req.request_id}
                    onClick={() => handleCaregiverAction(approveCaregiver, req.request_id)}
                  >
                    {t("access.approve")}
                  </button>
                  <button
                    type="button"
                    className="btn btn-ghost"
                    disabled={busyReqId === req.request_id}
                    onClick={() => handleCaregiverAction(revokeCaregiver, req.request_id)}
                  >
                    {t("access.decline")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      )}

      {/* ---------- report CTA (when no documents uploaded yet) ---------- */}
      {documents.length === 0 && (
        <section className="cta-card">
          <div className="cta-icon" aria-hidden="true">
            <FileTextIcon size={24} />
          </div>
          <div className="cta-copy">
            <h3>{t("dash.understandTitle")}</h3>
            <p>{t("dash.understandDesc")}</p>
          </div>
          <button type="button" className="btn btn-primary" onClick={() => go("Documents")}>
            {t("dash.understandBtn")}
          </button>
        </section>
      )}

      {/* ---------- KPI stats ---------- */}
      <section className="stats-grid">
        <StatCard
          label={t("stat.recovery")}
          icon={<HeartPulseIcon size={18} />}
          tone={agents.recovery === "attention" ? "red" : "green"}
          value={t(`status.${agents.recovery}`)}
          hint={t(`rec.${agents.recovery}`)}
        />
        <StatCard
          label={t("stat.medication")}
          icon={<PillIcon size={18} />}
          tone="blue"
          value={`${adherence}%`}
          hint={t("stat.medsTaken", { taken, total: medicines.length })}
        />
        <StatCard
          label={t("stat.followups")}
          icon={<CalendarIcon size={18} />}
          tone="teal"
          value={t("stat.pendingN", { n: pending })}
          hint={t("stat.completedN", { n: done })}
        />
        <StatCard
          label={t("stat.care")}
          icon={
            agents.overall === "attention" ? (
              <AlertCircleIcon size={18} />
            ) : (
              <CheckCircleIcon size={18} />
            )
          }
          tone={agents.overall === "attention" ? "red" : "green"}
          value={t(`status.${agents.overall}`)}
          hint={alertCode ? t(`alert.${alertCode}`) : t("dash.noAlert")}
        />
      </section>

      {/* ---------- chart + coordinator ---------- */}
      <section className="dashboard-grid">
        <Panel
          title={t("dash.recoveryTrend")}
          subtitle={t("dash.recentProgress")}
          action={
            <button type="button" className="btn-link" onClick={() => go("Recovery")}>
              <span>{t("common.viewDetails")}</span>
              <ArrowRightIcon size={14} />
            </button>
          }
        >
          <PainChart data={recovery} emptyText={t("dash.trendEmpty")} />
        </Panel>

        <Panel
          title={t("dash.aiCoordinator")}
          subtitle={t("dash.latestInsights")}
          action={
            <span className="panel-badge-icon">
              <ActivityIcon size={17} />
            </span>
          }
        >
          <div className={agents.overall === "attention" ? "insight insight-red" : "insight insight-green"}>
            <strong>{alertCode ? t(`alert.${alertCode}`) : t("dash.noAlert")}</strong>
            <p>{t(`rec.${agents.recovery}`)}</p>
          </div>
          <button
            type="button"
            className="btn btn-outline btn-block"
            onClick={() => go("Care Coordinator")}
          >
            <span>{t("dash.viewPlan")}</span>
            <ArrowRightIcon size={15} />
          </button>
        </Panel>
      </section>

      {/* ---------- today's medication tasks ---------- */}
      <Panel title={t("dash.tasksTitle")} subtitle={t("dash.tasksSub")}>
        {medicines.length === 0 ? (
          <EmptyState
            icon={<PillIcon size={28} />}
            title={t("dash.noTasks")}
            hint={t("dash.noTasksHint")}
            action={
              <button type="button" className="btn btn-primary" onClick={() => go("Documents")}>
                {t("dash.uploadCta")}
              </button>
            }
          />
        ) : (
          <div className="task-list">
            {medicines.map((med) => (
              <div className={med.taken ? "task done" : "task"} key={med.id}>
                <div className="task-check">
                  {med.taken ? <CheckIcon size={15} /> : <ClockIcon size={15} />}
                </div>
                <div className="task-body">
                  <strong>{t("dash.takeMed", { name: med.name })}</strong>
                  <p>
                    {med.dosage || t("meds.dosageNone")}
                    {(med[`schedule_${lang}`] || med.schedule)
                      ? ` · ${med[`schedule_${lang}`] || med.schedule}`
                      : ""}
                  </p>
                </div>
                {med.taken ? (
                  <StatusPill status="good" label={t("common.takenTick")} />
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busyMedId === med.id}
                    onClick={() => handleTake(med.id)}
                  >
                    {busyMedId === med.id ? t("common.saving") : t("common.markTaken")}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* ---------- caregiver access management ---------- */}
      <Panel title={t("access.title")} subtitle={t("access.subtitle")}>
        {authorizedCaregivers?.length > 0 ? (
          <div className="task-list">
            {authorizedCaregivers.map((cg) => (
              <div className="task" key={cg.request_id}>
                <div className="task-icon-box teal">
                  <UserCheckIcon size={18} />
                </div>
                <div className="task-body">
                  <strong>{cg.caregiver_name}</strong>
                  <p>{cg.caregiver_email}</p>
                </div>
                <div className="btn-row">
                  <StatusPill status="good" label={t("cg.statusActive")} />
                  <button
                    type="button"
                    className="btn btn-ghost"
                    disabled={busyReqId === cg.request_id}
                    onClick={() => handleCaregiverAction(revokeCaregiver, cg.request_id)}
                  >
                    {t("access.revoke")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted">{t("access.none")}</p>
        )}
      </Panel>
    </div>
  );
}
