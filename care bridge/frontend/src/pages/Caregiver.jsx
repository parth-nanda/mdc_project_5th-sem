import { useState } from "react";
import { Avatar, Panel, StatCard, PainChart, StatusPill, EmptyState } from "../components/common";
import AgentWorkflow from "../components/AgentWorkflow";
import { formatDate } from "../lib";
import {
  ActivityIcon,
  AlertCircleIcon,
  CalendarIcon,
  CheckCircleIcon,
  CheckIcon,
  ClockIcon,
  HeartPulseIcon,
  PillIcon,
  UserCheckIcon,
  UsersIcon,
} from "../components/Icons";

export default function Caregiver({ app }) {
  const {
    t,
    lang,
    user,
    patient,
    medicines,
    recovery,
    followups,
    agents,
    authorizedPatients,
    selectedPatientId,
    selectCaregiverPatient,
    allPatients,
    myRequests,
    requestPatientAccess,
    revokeCaregiver,
  } = app;

  const [targetPatientId, setTargetPatientId] = useState("");
  const [sending, setSending] = useState(false);
  const [revokingId, setRevokingId] = useState(null);

  const taken = medicines.filter((m) => m.taken).length;
  const adherence = medicines.length ? Math.round((taken / medicines.length) * 100) : 0;
  const pending = followups.filter((f) => !f.completed).length;
  const done = followups.length - pending;

  const activeOrPendingIds = new Set(
    (myRequests || [])
      .filter((r) => r.status === "active" || r.status === "pending")
      .map((r) => r.patient_id)
  );
  const requestablePatients = (allPatients || []).filter((p) => !activeOrPendingIds.has(p.id));

  async function handleRequestSubmit(e) {
    e.preventDefault();
    if (!targetPatientId || sending) return;
    try {
      setSending(true);
      await requestPatientAccess(Number(targetPatientId));
      setTargetPatientId("");
    } finally {
      setSending(false);
    }
  }

  async function handleRevoke(requestId) {
    try {
      setRevokingId(requestId);
      await revokeCaregiver(requestId);
    } finally {
      setRevokingId(null);
    }
  }

  return (
    <div className="content">
      <div className="page-title">
        <p>{t("cg.subtitle")}</p>
      </div>

      {/* ---------- authorized patient selector ---------- */}
      {authorizedPatients.length === 0 ? (
        <Panel className="panel-amber">
          <EmptyState
            icon={<UsersIcon size={28} />}
            title={t("cg.noneTitle")}
            hint={t("cg.noneDesc")}
          />
        </Panel>
      ) : (
        <Panel title={t("cg.authorized")} subtitle={t("cg.select")}>
          <select
            className="select"
            value={selectedPatientId || ""}
            onChange={(e) => selectCaregiverPatient(Number(e.target.value))}
          >
            {authorizedPatients.map((item) => (
              <option key={item.patient_id} value={item.patient_id}>
                {item.name} — {item.email}
              </option>
            ))}
          </select>
        </Panel>
      )}

      {/* ---------- authorized patient clinical view ---------- */}
      {patient && authorizedPatients.length > 0 && (
        <>
          <Panel>
            <div className="patient-head">
              <Avatar name={patient.name || user.name} size="lg" />
              <div>
                <h3>{patient.name}</h3>
                <p className="muted">{patient.email}</p>
              </div>
            </div>
          </Panel>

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
              hint={agents.alerts[0] ? t(`alert.${agents.alerts[0]}`) : t("dash.noAlert")}
            />
          </section>

          {agents.alerts.length > 0 && (
            <Panel title={t("cg.alertTitle")} subtitle={t("cg.alertDesc")} className="panel-red">
              {agents.alerts.map((code) => (
                <div className="alert-item" key={code}>
                  {t(`alert.${code}`)}
                </div>
              ))}
            </Panel>
          )}

          <section className="dashboard-grid">
            <Panel title={t("cg.trendTitle")} subtitle={t("cg.trendSub")}>
              <PainChart data={recovery} emptyText={t("dash.trendEmpty")} />
            </Panel>
            <Panel title={t("cg.workflowTitle")} subtitle={t("cg.workflowSub")}>
              <AgentWorkflow steps={agents.workflow} />
            </Panel>
          </section>

          <Panel title={t("cg.medsTitle")} subtitle={t("cg.medsSub")}>
            {medicines.length === 0 ? (
              <p className="muted">{t("cg.noMeds")}</p>
            ) : (
              <div className="task-list">
                {medicines.map((med) => (
                  <div className={med.taken ? "task done" : "task"} key={med.id}>
                    <div className="task-check">
                      {med.taken ? <CheckIcon size={15} /> : <ClockIcon size={15} />}
                    </div>
                    <div className="task-body">
                      <strong>{med.name}</strong>
                      <p>
                        {med.dosage || t("meds.dosageNone")}
                        {(med[`schedule_${lang}`] || med.schedule)
                          ? ` · ${med[`schedule_${lang}`] || med.schedule}`
                          : ""}
                      </p>
                    </div>
                    <StatusPill
                      status={med.taken ? "good" : "pending"}
                      label={med.taken ? t("common.taken") : t("common.pending")}
                    />
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel title={t("cg.fuTitle")} subtitle={t("cg.fuSub")}>
            {followups.length === 0 ? (
              <p className="muted">{t("cg.noFu")}</p>
            ) : (
              <div className="task-list">
                {followups.map((item) => (
                  <div className={item.completed ? "task done" : "task"} key={item.id}>
                    <div className="task-check">
                      {item.completed ? <CheckIcon size={15} /> : <ClockIcon size={15} />}
                    </div>
                    <div className="task-body">
                      <strong>{item.title}</strong>
                      <p>{item.date ? formatDate(item.date, lang) : t("common.dateNotSpecified")}</p>
                    </div>
                    <StatusPill
                      status={item.completed ? "good" : "pending"}
                      label={item.completed ? t("common.completed") : t("common.pending")}
                    />
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <div className="insight insight-teal">
            <strong className="insight-title-row">
              <ActivityIcon size={16} />
              <span>{t("cg.summaryTitle")}</span>
            </strong>
            <p>{t(`care.${agents.overall}`)}</p>
            <p className="fine-print">{t("care.disclaimer")}</p>
          </div>
        </>
      )}

      {/* ---------- request patient access & track status ---------- */}
      <section className="dashboard-grid">
        <Panel title={t("cg.requestTitle")} subtitle={t("cg.requestSub")}>
          <form onSubmit={handleRequestSubmit} className="inline-add-form">
            <div className="request-row">
              <select
                className="select"
                value={targetPatientId}
                onChange={(e) => setTargetPatientId(e.target.value)}
                disabled={sending || requestablePatients.length === 0}
              >
                <option value="">{t("cg.requestSelect")}</option>
                {requestablePatients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.email})
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={!targetPatientId || sending}
              >
                {sending ? t("cg.requestSending") : t("cg.requestBtn")}
              </button>
            </div>
          </form>
        </Panel>

        <Panel title={t("cg.sentTitle")} subtitle={t("cg.sentSub")}>
          {myRequests?.length === 0 ? (
            <p className="muted">{t("cg.noSent")}</p>
          ) : (
            <div className="task-list">
              {myRequests.map((req) => (
                <div className="task" key={req.request_id}>
                  <div className="task-icon-box teal">
                    <UserCheckIcon size={17} />
                  </div>
                  <div className="task-body">
                    <strong>{req.patient_name}</strong>
                    <p>{req.patient_email}</p>
                  </div>
                  <div className="btn-row">
                    <StatusPill
                      status={
                        req.status === "active"
                          ? "good"
                          : req.status === "pending"
                          ? "pending"
                          : "gray"
                      }
                      label={
                        req.status === "active"
                          ? t("cg.statusActive")
                          : req.status === "pending"
                          ? t("cg.statusPending")
                          : t("cg.statusRevoked")
                      }
                    />
                    {req.status === "pending" && (
                      <button
                        type="button"
                        className="btn btn-ghost"
                        disabled={revokingId === req.request_id}
                        onClick={() => handleRevoke(req.request_id)}
                      >
                        {t("cg.withdraw")}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </section>
    </div>
  );
}
