import { useState } from "react";
import { api } from "../lib";
import { EmptyState, Panel, StatusPill } from "../components/common";
import { PillIcon, PlusIcon } from "../components/Icons";

export default function Medicines({ app }) {
  const { t, lang, user, medicines, markTaken, reload, notify, errorText, go } = app;
  const [busyId, setBusyId] = useState(null);
  const [adding, setAdding] = useState(false);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState("");
  const [dosage, setDosage] = useState("");
  const [schedule, setSchedule] = useState("");

  async function handleTake(id) {
    setBusyId(id);
    try {
      await markTaken(id);
    } finally {
      setBusyId(null);
    }
  }

  async function handleAdd(e) {
    e.preventDefault();
    if (!name.trim() || saving) return;
    try {
      setSaving(true);
      await api(`/medicines/${user.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          dosage: dosage.trim() || null,
          schedule: schedule.trim() || null,
        }),
      });
      setName("");
      setDosage("");
      setSchedule("");
      setAdding(false);
      notify(t("meds.addedToast"));
      await reload();
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="content">
      <div className="page-header-row">
        <div className="page-title">
          <p>{t("meds.subtitle")}</p>
        </div>
        <button
          type="button"
          className="btn btn-outline"
          onClick={() => setAdding((v) => !v)}
        >
          <PlusIcon size={16} />
          <span>{t("meds.addBtn")}</span>
        </button>
      </div>

      {adding && (
        <Panel title={t("meds.addTitle")}>
          <form onSubmit={handleAdd} className="inline-add-form">
            <div className="form-grid-3">
              <label>
                <span>{t("docs.name")}</span>
                <input
                  type="text"
                  value={name}
                  placeholder={t("docs.medName")}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </label>
              <label>
                <span>{t("docs.dosage")}</span>
                <input
                  type="text"
                  value={dosage}
                  placeholder={t("docs.dosageEx")}
                  onChange={(e) => setDosage(e.target.value)}
                />
              </label>
              <label>
                <span>{t("docs.schedule")}</span>
                <input
                  type="text"
                  value={schedule}
                  placeholder={t("docs.scheduleEx")}
                  onChange={(e) => setSchedule(e.target.value)}
                />
              </label>
            </div>
            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={saving || !name.trim()}>
                {saving ? t("common.saving") : t("common.save")}
              </button>
              <button type="button" className="btn btn-ghost" onClick={() => setAdding(false)}>
                {t("common.cancel")}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {medicines.length === 0 ? (
        <Panel>
          <EmptyState
            icon={<PillIcon size={28} />}
            title={t("meds.empty")}
            hint={t("meds.emptyHint")}
            action={
              <button type="button" className="btn btn-primary" onClick={() => go("Documents")}>
                {t("dash.uploadCta")}
              </button>
            }
          />
        </Panel>
      ) : (
        <div className="medicine-grid">
          {medicines.map((med) => (
            <div className={med.taken ? "medicine-card done" : "medicine-card"} key={med.id}>
              <div className="medicine-icon" aria-hidden="true">
                <PillIcon size={20} />
              </div>
              <div className="medicine-info">
                <h3>{med.name}</h3>
                <p className="dose">{med.dosage || t("meds.dosageNone")}</p>
                <span>{med[`schedule_${lang}`] || med.schedule || t("meds.scheduleNone")}</span>
              </div>
              <div className="medicine-action">
                {med.taken ? (
                  <StatusPill status="good" label={t("common.takenTick")} />
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busyId === med.id}
                    onClick={() => handleTake(med.id)}
                  >
                    {busyId === med.id ? t("common.saving") : t("common.markTaken")}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
