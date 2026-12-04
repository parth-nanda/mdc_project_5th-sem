import { useState } from "react";
import { api, formatDate } from "../lib";
import { EmptyState, Panel, StatusPill } from "../components/common";
import { CalendarIcon, PlusIcon } from "../components/Icons";

export default function Followups({ app }) {
  const { t, lang, user, followups, completeFollowup, reload, notify, errorText, go } = app;
  const [busyId, setBusyId] = useState(null);
  const [adding, setAdding] = useState(false);
  const [saving, setSaving] = useState(false);
  const [title, setTitle] = useState("");
  const [date, setDate] = useState("");

  async function handleComplete(id) {
    setBusyId(id);
    try {
      await completeFollowup(id);
    } finally {
      setBusyId(null);
    }
  }

  async function handleAdd(e) {
    e.preventDefault();
    if (!title.trim() || saving) return;
    try {
      setSaving(true);
      await api(`/followups/${user.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: title.trim(),
          date: date || null,
        }),
      });
      setTitle("");
      setDate("");
      setAdding(false);
      notify(t("fu.addedToast"));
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
          <p>{t("fu.subtitle")}</p>
        </div>
        <button
          type="button"
          className="btn btn-outline"
          onClick={() => setAdding((v) => !v)}
        >
          <PlusIcon size={16} />
          <span>{t("fu.addBtn")}</span>
        </button>
      </div>

      {adding && (
        <Panel title={t("fu.addTitle")}>
          <form onSubmit={handleAdd} className="inline-add-form">
            <div className="form-grid">
              <label>
                <span>{t("docs.apptName")}</span>
                <input
                  type="text"
                  value={title}
                  placeholder={t("docs.apptEx")}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </label>
              <label>
                <span>{t("docs.date")}</span>
                <input
                  type="date"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              </label>
            </div>
            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={saving || !title.trim()}>
                {saving ? t("common.saving") : t("common.save")}
              </button>
              <button type="button" className="btn btn-ghost" onClick={() => setAdding(false)}>
                {t("common.cancel")}
              </button>
            </div>
          </form>
        </Panel>
      )}

      {followups.length === 0 ? (
        <Panel>
          <EmptyState
            icon={<CalendarIcon size={28} />}
            title={t("fu.empty")}
            hint={t("fu.emptyHint")}
            action={
              <button type="button" className="btn btn-primary" onClick={() => go("Documents")}>
                {t("dash.uploadCta")}
              </button>
            }
          />
        </Panel>
      ) : (
        <div className="followup-list">
          {followups.map((item) => (
            <div className={item.completed ? "followup-card done" : "followup-card"} key={item.id}>
              <div className="followup-date">
                {item.date ? formatDate(item.date, lang) : "—"}
              </div>
              <div className="followup-body">
                <h3>{item.title}</h3>
                {!item.date && <p>{t("common.dateNotSpecified")}</p>}
              </div>
              {item.completed ? (
                <StatusPill status="good" label={t("common.completedTick")} />
              ) : (
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busyId === item.id}
                  onClick={() => handleComplete(item.id)}
                >
                  {busyId === item.id ? t("common.saving") : t("common.complete")}
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
