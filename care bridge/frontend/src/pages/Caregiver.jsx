import { Avatar, Panel, StatCard, PainChart, StatusPill, EmptyState } from "../components/common";
import AgentWorkflow from "../components/AgentWorkflow";
import { formatDate } from "../lib";

export default function Caregiver({ app }) {
  const {
    t, lang, user, patient, medicines, recovery, followups, agents,
    authorizedPatients, selectedPatientId, selectCaregiverPatient,
  } = app;

  const taken = medicines.filter((m) => m.taken).length;
  const adherence = medicines.length ? Math.round((taken / medicines.length) * 100) : 0;
  const pending = followups.filter((f) => !f.completed).length;
  const done = followups.length - pending;

  return (
    <div className="content">
      <div className="page-title"><p>{t("cg.subtitle")}</p></div>

      {authorizedPatients.length === 0 ? (
        <Panel className="panel-amber">
          <EmptyState icon="👥" title={t("cg.noneTitle")} hint={t("cg.noneDesc")} />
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
            <StatCard label={t("stat.recovery")} icon="♥" tone="green"
              value={t(`status.${agents.recovery}`)} hint={t(`rec.${agents.recovery}`)} />
            <StatCard label={t("stat.medication")} icon="💊" tone="orange"
              value={`${adherence}%`} hint={t("stat.medsTaken", { taken, total: medicines.length })} />
            <StatCard label={t("stat.followups")} icon="📅" tone="blue"
              value={t("stat.pendingN", { n: pending })} hint={t("stat.completedN", { n: done })} />
            <StatCard label={t("stat.care")} icon={agents.overall === "attention" ? "!" : "✓"}
              tone={agents.overall === "attention" ? "red" : "green"}
              value={t(`status.${agents.overall}`)}
              hint={agents.alerts[0] ? t(`alert.${agents.alerts[0]}`) : t("dash.noAlert")} />
          </section>

          {agents.alerts.length > 0 && (
            <Panel title={`⚠️ ${t("cg.alertTitle")}`} subtitle={t("cg.alertDesc")} className="panel-red">
              {agents.alerts.map((code) => (
                <div className="alert-item" key={code}>{t(`alert.${code}`)}</div>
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
            {medicines.length === 0 ? <p className="muted">{t("cg.noMeds")}</p> : (
              <div className="task-list">
                {medicines.map((med) => (
                  <div className={med.taken ? "task done" : "task"} key={med.id}>
                    <div className="task-check">{med.taken ? "✓" : "○"}</div>
                    <div className="task-body">
                      <strong>{med.name}</strong>
                      <p>{med.dosage || t("meds.dosageNone")}
                        {(med[`schedule_${lang}`] || med.schedule) ? ` · ${med[`schedule_${lang}`] || med.schedule}` : ""}
                      </p>
                    </div>
                    <StatusPill status={med.taken ? "good" : "pending"}
                      label={med.taken ? t("common.taken") : t("common.pending")} />
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel title={t("cg.fuTitle")} subtitle={t("cg.fuSub")}>
            {followups.length === 0 ? <p className="muted">{t("cg.noFu")}</p> : (
              <div className="task-list">
                {followups.map((item) => (
                  <div className={item.completed ? "task done" : "task"} key={item.id}>
                    <div className="task-check">{item.completed ? "✓" : "○"}</div>
                    <div className="task-body">
                      <strong>{item.title}</strong>
                      <p>{item.date ? formatDate(item.date, lang) : t("common.dateNotSpecified")}</p>
                    </div>
                    <StatusPill status={item.completed ? "good" : "pending"}
                      label={item.completed ? t("common.completed") : t("common.pending")} />
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <div className="insight insight-purple">
            <strong>✦ {t("cg.summaryTitle")}</strong>
            <p>{t(`care.${agents.overall}`)}</p>
            <p className="fine-print">{t("care.disclaimer")}</p>
          </div>
        </>
      )}
    </div>
  );
}
