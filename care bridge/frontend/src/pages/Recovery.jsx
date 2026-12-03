import { useState } from "react";
import { api, formatDate } from "../lib";
import { Panel, StatusPill, EmptyState } from "../components/common";

const faces = ["😀", "🙂", "🙂", "😐", "😐", "😕", "😟", "😣", "😖", "😫", "😭"];
const energyFaces = ["😴", "😪", "😪", "🥱", "😐", "🙂", "🙂", "😃", "😃", "💪", "💪"];

function Slider({ label, hint, value, onChange, icons }) {
  return (
    <div className="slider-field">
      <div className="slider-top">
        <label>{label}</label>
        <span className="slider-value">{icons[value]} {value}</span>
      </div>
      <input type="range" min="0" max="10" step="1" value={value}
        onChange={(e) => onChange(Number(e.target.value))} />
      <div className="slider-hint">{hint}</div>
    </div>
  );
}

export default function Recovery({ app }) {
  const { t, lang, user, recovery, agents, reload, notify, errorText } = app;

  const todayIso = new Date().toISOString().slice(0, 10);
  const [date, setDate] = useState(todayIso);
  const [pain, setPain] = useState(3);
  const [energy, setEnergy] = useState(6);
  const [temperature, setTemperature] = useState("");
  const [tookMeds, setTookMeds] = useState(false);
  const [saving, setSaving] = useState(false);

  async function submit(event) {
    event.preventDefault();
    try {
      setSaving(true);
      const result = await api(`/recovery/${user.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ date, pain, energy, temperature: temperature.trim(), medicine_taken: tookMeds }),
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
      <div className="page-title"><p>{t("rec.subtitle")}</p></div>

      <Panel title={t("rec.checkinTitle")} subtitle={t("rec.checkinDesc")}>
        <form className="checkin-form" onSubmit={submit}>
          <Slider label={t("rec.pain")} hint={t("rec.painHint")} value={pain} onChange={setPain} icons={faces} />
          <Slider label={t("rec.energy")} hint={t("rec.energyHint")} value={energy} onChange={setEnergy} icons={energyFaces} />

          <div className="form-grid">
            <label>
              <span>{t("rec.date")}</span>
              <input type="date" value={date} max={todayIso} required onChange={(e) => setDate(e.target.value)} />
            </label>
            <label>
              <span>{t("rec.temperature")}</span>
              <input type="text" inputMode="decimal" value={temperature} placeholder={t("rec.tempEx")}
                onChange={(e) => setTemperature(e.target.value)} />
            </label>
          </div>

          <label className="check-row">
            <input type="checkbox" checked={tookMeds} onChange={(e) => setTookMeds(e.target.checked)} />
            <span>{t("rec.tookMeds")}</span>
          </label>

          <button type="submit" className="btn btn-primary btn-lg btn-block" disabled={saving}>
            {t("rec.save")}
          </button>
        </form>
      </Panel>

      <div className="summary-row">
        <div className="summary-card">
          <span>{t("rec.currentStatus")}</span>
          <strong><StatusPill status={agents.recovery} label={t(`status.${agents.recovery}`)} /></strong>
        </div>
        <div className="summary-card">
          <span>{t("rec.latestPain")}</span>
          <strong>{latest?.pain ?? "–"}<small> /10</small></strong>
        </div>
        <div className="summary-card">
          <span>{t("rec.latestEnergy")}</span>
          <strong>{latest?.energy ?? "–"}<small> /10</small></strong>
        </div>
      </div>

      <div className="insight insight-purple">
        <strong>✦ {t("rec.agentTitle")}</strong>
        <p>{t(`rec.${agents.recovery}`)}</p>
      </div>

      <Panel title={t("rec.historyTitle")} subtitle={t("rec.historySub")}>
        {recovery.length === 0 ? (
          <EmptyState icon="📝" title={t("rec.historyEmpty")} />
        ) : (
          <div className="history-list">
            {recovery.slice().reverse().map((item) => (
              <div className="history-row" key={item.id}>
                <strong>{formatDate(item.date, lang)}</strong>
                <span>{t("rec.painShort")}: <b>{item.pain ?? "–"}</b></span>
                <span>{t("rec.energyShort")}: <b>{item.energy ?? "–"}</b></span>
                <span>{t("rec.tempShort")}: <b>{item.temperature || "–"}</b></span>
                <span>{t("rec.medsShort")}: <b>{item.medicine_taken ? t("common.takenTick") : t("rec.notMarked")}</b></span>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
