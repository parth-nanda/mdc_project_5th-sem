import { useState } from "react";
import { api, formatDate, localTodayIso } from "../lib";
import { Panel, StatusPill, EmptyState } from "../components/common";
import { ActivityIcon, HeartPulseIcon } from "../components/Icons";

function PainSeverityPill({ value, t }) {
  if (value <= 3) return <span className="pill pill-green">{t("rec.painMild")}</span>;
  if (value <= 6) return <span className="pill pill-amber">{t("rec.painModerate")}</span>;
  return <span className="pill pill-red">{t("rec.painSevere")}</span>;
}

function EnergySeverityPill({ value, t }) {
  if (value >= 7) return <span className="pill pill-green">{t("rec.energyGood")}</span>;
  if (value >= 4) return <span className="pill pill-amber">{t("rec.energyModerate")}</span>;
  return <span className="pill pill-red">{t("rec.energyLow")}</span>;
}

function Slider({ label, hint, value, onChange, badge }) {
  return (
    <div className="slider-field">
      <div className="slider-top">
        <label>{label}</label>
        <div className="slider-meta">
          {badge}
          <span className="slider-value">{value}/10</span>
        </div>
      </div>
      <input
        type="range"
        min="0"
        max="10"
        step="1"
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
      <div className="slider-hint">{hint}</div>
    </div>
  );
}

export default function Recovery({ app }) {
  const { t, lang, user, recovery, agents, reload, notify, errorText } = app;

  const todayIso = localTodayIso();
  const [date, setDate] = useState(todayIso);
  const [pain, setPain] = useState(3);
  const [energy, setEnergy] = useState(6);
  const [temperature, setTemperature] = useState("");
  const [tookMeds, setTookMeds] = useState(false);
  const [saving, setSaving] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (saving) return;
    try {
      setSaving(true);
      const result = await api(`/recovery/${user.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          date,
          pain,
          energy,
          temperature: temperature.trim() || null,
          medicine_taken: tookMeds,
        }),
      });
      const status = result?.analysis?.status || "monitoring";
      notify(`${t("rec.saved")}. ${t(`rec.${status}`)}`, status === "attention" ? "error" : "success");
      setTemperature("");
      setTookMeds(false);
      await reload();
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setSaving(false);
    }
  }

  const latest = recovery.length ? recovery[recovery.length - 1] : null;

  return (
    <div className="content">
      <div className="page-title">
        <p>{t("rec.subtitle")}</p>
      </div>

      <Panel title={t("rec.checkinTitle")} subtitle={t("rec.checkinDesc")}>
        <form className="checkin-form" onSubmit={submit}>
          <Slider
            label={t("rec.pain")}
            hint={t("rec.painHint")}
            value={pain}
            onChange={setPain}
            badge={<PainSeverityPill value={pain} t={t} />}
          />
          <Slider
            label={t("rec.energy")}
            hint={t("rec.energyHint")}
            value={energy}
            onChange={setEnergy}
            badge={<EnergySeverityPill value={energy} t={t} />}
          />

          <div className="form-grid">
            <label>
              <span>{t("rec.date")}</span>
              <input
                type="date"
                value={date}
                max={todayIso}
                required
                onChange={(e) => setDate(e.target.value)}
              />
            </label>
            <label>
              <span>{t("rec.temperature")}</span>
              <input
                type="text"
                inputMode="decimal"
                value={temperature}
                placeholder={t("rec.tempEx")}
                onChange={(e) => setTemperature(e.target.value)}
              />
            </label>
          </div>

          <label className="check-row">
            <input
              type="checkbox"
              checked={tookMeds}
              onChange={(e) => setTookMeds(e.target.checked)}
            />
            <span>{t("rec.tookMeds")}</span>
          </label>

          <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={saving}>
            {saving ? t("rec.saving") : t("rec.save")}
          </button>
        </form>
      </Panel>

      <div className="summary-row">
        <div className="summary-card">
          <span>{t("rec.currentStatus")}</span>
          <strong>
            <StatusPill status={agents.recovery} label={t(`status.${agents.recovery}`)} />
          </strong>
        </div>
        <div className="summary-card">
          <span>{t("rec.latestPain")}</span>
          <strong>
            {latest?.pain ?? "–"}
            <small> /10</small>
          </strong>
        </div>
        <div className="summary-card">
          <span>{t("rec.latestEnergy")}</span>
          <strong>
            {latest?.energy ?? "–"}
            <small> /10</small>
          </strong>
        </div>
      </div>

      <div className="insight insight-teal">
        <strong className="insight-title-row">
          <ActivityIcon size={16} />
          <span>{t("rec.agentTitle")}</span>
        </strong>
        <p>{t(`rec.${agents.recovery}`)}</p>
      </div>

      <Panel title={t("rec.historyTitle")} subtitle={t("rec.historySub")}>
        {recovery.length === 0 ? (
          <EmptyState icon={<HeartPulseIcon size={28} />} title={t("rec.historyEmpty")} />
        ) : (
          <div className="history-list">
            {recovery
              .slice()
              .reverse()
              .map((item) => (
                <div className="history-row" key={item.id}>
                  <strong>{formatDate(item.date, lang)}</strong>
                  <span>
                    {t("rec.painShort")}: <b>{item.pain ?? "–"}/10</b>
                  </span>
                  <span>
                    {t("rec.energyShort")}: <b>{item.energy ?? "–"}/10</b>
                  </span>
                  <span>
                    {t("rec.tempShort")}: <b>{item.temperature || "–"}</b>
                  </span>
                  <span>
                    {t("rec.medsShort")}:{" "}
                    <StatusPill
                      status={item.medicine_taken ? "good" : "gray"}
                      label={item.medicine_taken ? t("common.takenTick") : t("rec.notMarked")}
                    />
                  </span>
                </div>
              ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
