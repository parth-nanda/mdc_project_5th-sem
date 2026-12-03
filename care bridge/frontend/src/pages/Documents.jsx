import { useState } from "react";
import { api } from "../lib";
import { Panel, EmptyState } from "../components/common";
import ReportExplainer from "../components/ReportExplainer";

const ALLOWED = [".pdf", ".png", ".jpg", ".jpeg"];

const BLOCKED = ["needs_review", "unreadable"];

function planFrom(carePlan = {}) {
  return {
    medicines: (carePlan.medicines || []).map((m) => ({
      name: m.name || "",
      dosage: m.dosage || "",
      schedule: m.schedule || "",
      duration: m.duration || "",
    })),
    followups: (carePlan.followups || []).map((f) => ({
      title: f.title || "",
      date: f.date && f.date !== "None" ? f.date : "",
    })),
    instructions: carePlan.instructions || [],
  };
}

/* Lines the reader was unsure about + spellings it fixed on its own */
function OcrHints({ t, quality }) {
  const lines = quality?.uncertain || [];
  const fixed = quality?.corrected || [];
  if (lines.length === 0 && fixed.length === 0) return null;
  return (
    <div className="ocr-hints">
      {lines.length > 0 && (
        <>
          <strong>🔍 {t("ocr.checkLines")}</strong>
          <ul>{lines.map((ln, i) => <li key={i}>{ln}</li>)}</ul>
        </>
      )}
      {fixed.length > 0 && (
        <>
          <strong>✏️ {t("ocr.autoFixed")}</strong>
          <p>{fixed.map(([a, b]) => `${a} → ${b}`).join(" · ")}</p>
        </>
      )}
    </div>
  );
}

/* Shown when the photo could not be read well enough to explain safely */
function ReviewText({ t, quality, text, setText, onSubmit, busy }) {
  const poor = quality?.level === "poor";
  return (
    <Panel className={poor ? "panel-red" : "panel-amber"}
      title={poor ? `⚠️ ${t("ocr.poorTitle")}` : `📝 ${t("ocr.lowTitle")}`}
      subtitle={poor ? t("ocr.poorDesc") : t("ocr.lowDesc")}>
      {quality && quality.words_total > 0 && (
        <p className="fine-print ocr-meta">
          {t("ocr.readability")}: <strong>{quality.score}%</strong> · {t("ocr.kept", { kept: quality.words_kept, total: quality.words_total })}
        </p>
      )}
      <OcrHints t={t} quality={quality} />
      <textarea
        className="ocr-text"
        value={text}
        rows={12}
        placeholder={t("ocr.placeholder")}
        onChange={(e) => setText(e.target.value)}
      />
      <ul className="ocr-tips">
        <li>{t("ocr.tip1")}</li>
        <li>{t("ocr.tip2")}</li>
        <li>{t("ocr.tip3")}</li>
      </ul>
      <button type="button" className="btn btn-primary btn-lg btn-block"
        onClick={onSubmit} disabled={busy || text.trim().length < 20}>
        {busy ? t("docs.analyzing") : `✦ ${t("ocr.explain")}`}
      </button>
    </Panel>
  );
}

/* =========================================================
   Upload → explain → verify → save.
   Lives in App so progress is kept when switching pages.
========================================================= */
export function useDocumentFlow({ user, t, notify, reload, errorText }) {
  const [analysis, setAnalysis] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [plan, setPlan] = useState({ medicines: [], followups: [], instructions: [] });
  const [saving, setSaving] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [viewing, setViewing] = useState(null); // { id, filename, explanation, text, quality }
  const [draftText, setDraftText] = useState("");
  const [reanalyzing, setReanalyzing] = useState(false);

  async function upload(file) {
    if (!file) return;

    const lower = file.name.toLowerCase();
    if (!ALLOWED.some((ext) => lower.endsWith(ext))) {
      notify(t("docs.badPdf"), "error");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      setUploading(true);
      setAnalysis(null);
      setViewing(null);
      setConfirmed(false);
      setPlan({ medicines: [], followups: [], instructions: [] });

      const data = await api(`/documents/upload/${user.id}`, { method: "POST", body: formData });

      setAnalysis(data);
      setDraftText(data.extracted_text || "");
      setPlan(planFrom(data.care_plan));
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setUploading(false);
    }
  }

  async function confirm() {
    if (!analysis?.document_id) {
      notify(t("docs.uploadFirst"), "error");
      return;
    }
    if (plan.medicines.some((m) => !m.name.trim())) {
      notify(t("docs.needMedName"), "error");
      return;
    }
    if (plan.followups.some((f) => !f.title.trim())) {
      notify(t("docs.needFuName"), "error");
      return;
    }

    try {
      setSaving(true);
      await api(`/documents/confirm/${analysis.document_id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          // The database has one "schedule" field, so the duration is kept inside it
          medicines: plan.medicines.map((m) => ({
            name: m.name.trim(),
            dosage: m.dosage.trim(),
            schedule: [m.schedule.trim(), m.duration.trim()].filter(Boolean).join(" · "),
          })),
          followups: plan.followups.map((f) => ({ title: f.title.trim(), date: f.date.trim() })),
        }),
      });
      setConfirmed(true);
      notify(t("docs.savedToast"));
      await reload();
    } catch (err) {
      notify(errorText(err), "error");
    } finally {
      setSaving(false);
    }
  }

  /* The person checked / corrected the text -> explain it again */
  async function reanalyze(documentId, text) {
    try {
      setReanalyzing(true);
      const data = await api(`/documents/reanalyze/${documentId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      return data;
    } catch (err) {
      notify(errorText(err), "error");
      return null;
    } finally {
      setReanalyzing(false);
    }
  }

  async function reanalyzeUpload() {
    const data = await reanalyze(analysis.document_id, draftText);
    if (!data) return;
    setAnalysis((prev) => ({ ...prev, ...data }));
    setPlan(planFrom(data.care_plan));
    setConfirmed(false);
  }

  async function reanalyzeViewing() {
    const data = await reanalyze(viewing.id, viewing.text);
    if (!data) return;
    setViewing((v) => ({ ...v, explanation: data.explanation, quality: data.ocr_quality, text: data.extracted_text }));
  }

  const setViewingText = (text) => setViewing((v) => ({ ...v, text }));

  async function openExisting(doc) {
    try {
      const data = await api(`/documents/explain/${doc.id}`);
      setViewing({
        id: data.document_id,
        filename: data.filename,
        explanation: data.explanation,
        text: data.extracted_text || "",
        quality: data.ocr_quality,
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      notify(errorText(err), "error");
    }
  }

  const editMed = (i, field, value) =>
    setPlan((p) => ({ ...p, medicines: p.medicines.map((m, n) => (n === i ? { ...m, [field]: value } : m)) }));
  const removeMed = (i) => setPlan((p) => ({ ...p, medicines: p.medicines.filter((_, n) => n !== i) }));
  const addMed = () =>
    setPlan((p) => ({ ...p, medicines: [...p.medicines, { name: "", dosage: "", schedule: "", duration: "" }] }));

  const editFu = (i, field, value) =>
    setPlan((p) => ({ ...p, followups: p.followups.map((f, n) => (n === i ? { ...f, [field]: value } : f)) }));
  const removeFu = (i) => setPlan((p) => ({ ...p, followups: p.followups.filter((_, n) => n !== i) }));
  const addFu = () => setPlan((p) => ({ ...p, followups: [...p.followups, { title: "", date: "" }] }));

  return {
    analysis, uploading, plan, saving, confirmed, viewing, setViewing,
    draftText, setDraftText, reanalyzing, reanalyzeUpload, reanalyzeViewing, setViewingText,
    upload, confirm, openExisting, editMed, removeMed, addMed, editFu, removeFu, addFu,
  };
}

/* ========================================================= */

export default function Documents({ app }) {
  const { t, documents, doc } = app;
  const [dragging, setDragging] = useState(false);

  const explanation = doc.viewing?.explanation || doc.analysis?.explanation;
  const docType = doc.analysis?.explanation?.document_type || doc.analysis?.analysis?.document_type;
  const uploadBlocked = BLOCKED.includes(doc.analysis?.explanation?.status);
  const viewingBlocked = BLOCKED.includes(doc.viewing?.explanation?.status);

  function onDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (!doc.uploading) doc.upload(event.dataTransfer.files?.[0]);
  }

  return (
    <div className="content">
      <div className="page-title">
        <p>{t("docs.subtitle")}</p>
      </div>

      {/* ---------- upload ---------- */}
      <div
        className={dragging ? "upload-zone dragging" : "upload-zone"}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <div className="upload-icon" aria-hidden="true">{doc.uploading ? "⏳" : "📄"}</div>
        <h3>{doc.uploading ? t("docs.analyzing") : t("docs.uploadTitle")}</h3>
        <p>{t("docs.uploadDesc")}</p>

        <label className={doc.uploading ? "btn btn-primary btn-lg disabled" : "btn btn-primary btn-lg"}>
          {doc.uploading ? t("docs.analyzing") : `📷 ${t("docs.choose")}`}
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,image/*,application/pdf"
            hidden
            disabled={doc.uploading}
            onChange={(e) => {
              doc.upload(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
        </label>
        <span className="upload-meta">{t("docs.drop")} · {t("docs.formats")}</span>
      </div>

      {/* ---------- explanation of an older report ---------- */}
      {doc.viewing && (
        <div className="result-block">
          <div className="result-head">
            <div>
              <span className="badge">{t("docs.viewing")}</span>
              <h2>{doc.viewing.filename}</h2>
            </div>
            <button type="button" className="btn btn-ghost" onClick={() => doc.setViewing(null)}>
              {t("docs.close")}
            </button>
          </div>
          {viewingBlocked ? (
            <ReviewText t={t} quality={doc.viewing.quality} text={doc.viewing.text}
              setText={doc.setViewingText} onSubmit={doc.reanalyzeViewing} busy={doc.reanalyzing} />
          ) : (
            <ReportExplainer explanation={doc.viewing.explanation} />
          )}
        </div>
      )}

      {/* ---------- fresh upload: understand → verify → save ---------- */}
      {!doc.viewing && doc.analysis && (
        <div className="result-block">
          <div className="result-head">
            <div>
              <span className="badge">{t("docs.aiAnalyzed")}</span>
              <h2>{doc.analysis.filename}</h2>
              {docType && (
                <p className="muted">
                  {t("docs.docType")}: <strong>{t(`docs.type.${docType}`)}</strong>
                </p>
              )}
            </div>
            <div className="steps">
              <span className="step done">{t("docs.step1")}</span>
              <span className={doc.confirmed ? "step done" : "step"}>{t("docs.step2")}</span>
            </div>
          </div>

          {uploadBlocked && (
            <ReviewText t={t} quality={doc.analysis.ocr_quality} text={doc.draftText}
              setText={doc.setDraftText} onSubmit={doc.reanalyzeUpload} busy={doc.reanalyzing} />
          )}

          {!uploadBlocked && doc.analysis?.extraction_method === "ocr" && (
            <Panel className="panel-amber" title={`📷 ${t("ocr.photoTitle")}`} subtitle={t("ocr.photoDesc")}>
              <OcrHints t={t} quality={doc.analysis.ocr_quality} />
            </Panel>
          )}

          {!uploadBlocked && <ReportExplainer explanation={explanation} />}

          {/* ----- verify & save ----- */}
          {!uploadBlocked && <Panel title={`${t("docs.verifyTitle")}`} subtitle={t("docs.verifyDesc")} className="verify-panel">
            <div className="verify-grid">
              {/* medicines */}
              <div className="verify-col">
                <h4>💊 {t("docs.medicines")} <small>· {t("docs.reviewCorrect")}</small></h4>
                {doc.plan.medicines.length === 0 && <p className="muted">{t("docs.noMeds")}</p>}

                {doc.plan.medicines.map((med, i) => (
                  <div className="edit-card" key={i}>
                    <div className="form-grid">
                      <label>
                        <span>{t("docs.name")}</span>
                        <input value={med.name} placeholder={t("docs.medName")}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editMed(i, "name", e.target.value)} />
                      </label>
                      <label>
                        <span>{t("docs.dosage")}</span>
                        <input value={med.dosage} placeholder={t("docs.dosageEx")}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editMed(i, "dosage", e.target.value)} />
                      </label>
                      <label>
                        <span>{t("docs.schedule")}</span>
                        <input value={med.schedule} placeholder={t("docs.scheduleEx")}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editMed(i, "schedule", e.target.value)} />
                      </label>
                      <label>
                        <span>{t("docs.duration")}</span>
                        <input value={med.duration} placeholder={t("docs.durationEx")}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editMed(i, "duration", e.target.value)} />
                      </label>
                    </div>
                    {!doc.confirmed && (
                      <button type="button" className="btn-link danger" onClick={() => doc.removeMed(i)}>
                        {t("docs.removeMed")}
                      </button>
                    )}
                  </div>
                ))}

                {!doc.confirmed && (
                  <button type="button" className="btn btn-outline" onClick={doc.addMed}>{t("docs.addMed")}</button>
                )}
              </div>

              {/* follow-ups */}
              <div className="verify-col">
                <h4>📅 {t("docs.followups")} <small>· {t("docs.reviewAppt")}</small></h4>
                {doc.plan.followups.length === 0 && <p className="muted">{t("docs.noFu")}</p>}

                {doc.plan.followups.map((fu, i) => (
                  <div className="edit-card" key={i}>
                    <div className="form-grid single">
                      <label>
                        <span>{t("docs.apptName")}</span>
                        <input value={fu.title} placeholder={t("docs.apptEx")}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editFu(i, "title", e.target.value)} />
                      </label>
                      <label>
                        <span>{t("docs.date")}</span>
                        <input type="date" value={fu.date}
                          disabled={doc.confirmed}
                          onChange={(e) => doc.editFu(i, "date", e.target.value)} />
                      </label>
                    </div>
                    {!doc.confirmed && (
                      <button type="button" className="btn-link danger" onClick={() => doc.removeFu(i)}>
                        {t("docs.removeFu")}
                      </button>
                    )}
                  </div>
                ))}

                {!doc.confirmed && (
                  <button type="button" className="btn btn-outline" onClick={doc.addFu}>{t("docs.addFu")}</button>
                )}
              </div>
            </div>

            {!doc.confirmed ? (
              <button type="button" className="btn btn-primary btn-lg btn-block"
                onClick={doc.confirm} disabled={doc.saving}>
                {doc.saving ? t("docs.saving") : t("docs.save")}
              </button>
            ) : (
              <div className="notice notice-green">
                <strong>{t("docs.confirmedTitle")}</strong>
                <p>{t("docs.confirmedDesc")}</p>
              </div>
            )}
          </Panel>}
        </div>
      )}

      {/* ---------- history ---------- */}
      <Panel title={t("docs.historyTitle")} subtitle={t("docs.historySub")}>
        {documents.length === 0 ? (
          <EmptyState icon="🗂️" title={t("docs.noDocs")} />
        ) : (
          <div className="doc-list">
            {documents.map((item) => (
              <div className="doc-row" key={item.id}>
                <div className="doc-icon" aria-hidden="true">📄</div>
                <div className="doc-name">
                  <strong>{item.filename}</strong>
                  <p>{t("docs.analyzedBy")} ✓</p>
                </div>
                <button type="button" className="btn btn-outline" onClick={() => doc.openExisting(item)}>
                  {t("docs.explainBtn")}
                </button>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
