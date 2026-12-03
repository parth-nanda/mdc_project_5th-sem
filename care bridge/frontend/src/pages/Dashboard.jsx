import { formatDate, greetingKey } from "../lib";
import { Panel, StatCard, EmptyState, PainChart, StatusPill } from "../components/common";

export default function Dashboard({ app }) {
  const { t, lang, user, patient, medicines, recovery, followups, documents, agents, go, markTaken } = app;

  const name = patient?.name || user.name;
  const taken = medicines.filter((m) => m.taken).length;
  const adherence = medicines.length ? Math.round((taken / medicines.length) * 100) : 0;
  const pending = followups.filter((f) => !f.completed).length;
  const done = followups.length - pending;

  const today = new Date().toISOString().slice(0, 10);
  const nextAppt = followups
    .filter((f) => !f.completed && f.date && String(f.date) >= today)
    .sort((a, b) => String(a.date).localeCompare(String(b.date)))[0];

  const alertCode = agents.alerts[0];

  return (
    <div className="content">
      {/* ---------- hero ---------- */}
      <section className="hero">
        <div>
          <p className="hero-label">{t("dash.journey")}</p>
          <h2>{t(greetingKey())}, {name} 👋</h2>
          <p>{t("dash.overview")}</p>
          {nextAppt && (
            <div className="hero-appt">
              📅 {t("dash.nextAppt")}: <strong>{formatDate(nextAppt.date, lang)}</strong> · {nextAppt.title}
            </div>
          )}
        </div>
        <div className="hero-status">
          <span className="status-dot" /> {t("dash.recoveryLabel")}: {t(`status.${agents.recovery}`)}
        </div>
      </section>

      {/* ---------- report CTA (only while there is no data) ---------- */}
      {documents.length === 0 && (
        <section className="cta-card">
          <div className="cta-icon" aria-hidden="true">📄</div>
          <div>
            <h3>{t("dash.understandTitle")}</h3>
            <p>{t("dash.understandDesc")}</p>
          </div>
          <button type="button" className="btn btn-primary btn-lg" onClick={() => go("Documents")}>
            {t("dash.understandBtn")}
          </button>
        </section>
      )}

      {/* ---------- stats ---------- */}
      <section className="stats-grid">
        <StatCard
          label={t("stat.recovery")} icon="♥" tone="green"
          value={t(`status.${agents.recovery}`)} hint={t(`rec.${agents.recovery}`)}
        />
        <StatCard
          label={t("stat.medication")} icon="💊" tone="orange"
          value={`${adherence}%`}
          hint={t("stat.medsTaken", { taken, total: medicines.length })}
        />
        <StatCard
          label={t("stat.followups")} icon="📅" tone="blue"
          value={t("stat.pendingN", { n: pending })}
          hint={t("stat.completedN", { n: done })}
        />
        <StatCard
          label={t("stat.care")} icon={agents.overall === "attention" ? "!" : "✓"}
          tone={agents.overall === "attention" ? "red" : "green"}
          value={t(`status.${agents.overall}`)}
          hint={alertCode ? t(`alert.${alertCode}`) : t("dash.noAlert")}
        />
      </section>

      {/* ---------- chart + AI ---------- */}
      <section className="dashboard-grid">
        <Panel
          title={t("dash.recoveryTrend")} subtitle={t("dash.recentProgress")}
          action={<button type="button" className="btn-link" onClick={() => go("Recovery")}>{t("common.viewDetails")} →</button>}
        >
          <PainChart data={recovery} emptyText={t("dash.trendEmpty")} />
        </Panel>

        <Panel title={t("dash.aiCoordinator")} subtitle={t("dash.latestInsights")}>
          <div className={agents.overall === "attention" ? "insight insight-red" : "insight insight-green"}>
            <strong>{alertCode ? t(`alert.${alertCode}`) : t("dash.noAlert")}</strong>
            <p>{t(`rec.${agents.recovery}`)}</p>
          </div>
          <button type="button" className="btn btn-outline btn-block" onClick={() => go("Care Coordinator")}>
            {t("dash.viewPlan")} →
          </button>
        </Panel>
      </section>

      {/* ---------- today's tasks ---------- */}
      <Panel title={t("dash.tasksTitle")} subtitle={t("dash.tasksSub")}>
        {medicines.length === 0 ? (
          <EmptyState
            icon="💊" title={t("dash.noTasks")} hint={t("dash.noTasksHint")}
            action={<button type="button" className="btn btn-primary" onClick={() => go("Documents")}>{t("dash.uploadCta")}</button>}
          />
        ) : (
          <div className="task-list">
            {medicines.map((med) => (
              <div className={med.taken ? "task done" : "task"} key={med.id}>
                <div className="task-check">{med.taken ? "✓" : "○"}</div>
                <div className="task-body">
                  <strong>{t("dash.takeMed", { name: med.name })}</strong>
                  <p>
                    {med.dosage || ""}
                    {(med[`schedule_${lang}`] || med.schedule) ? ` · ${med[`schedule_${lang}`] || med.schedule}` : ""}
                  </p>
                </div>
                {med.taken ? (
                  <StatusPill status="good" label={t("common.takenTick")} />
                ) : (
                  <button type="button" className="btn btn-primary" onClick={() => markTaken(med.id)}>
                    {t("common.markTaken")}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
