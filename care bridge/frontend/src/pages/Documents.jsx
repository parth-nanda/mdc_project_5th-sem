import { useState } from "react";
import { Panel, EmptyState } from "../components/common";
import ReportExplainer from "../components/ReportExplainer";
import {
  AlertCircleIcon,
  AlertTriangleIcon,
  CheckCircleIcon,
  FileTextIcon,
  PlusIcon,
  UploadCloudIcon,
} from "../components/Icons";

const BLOCKED = ["needs_review", "unreadable"];

function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function OcrHints({ t, quality }) {
  const lines = quality?.uncertain || [];
  const fixed = quality?.corrected || [];
  if (lines.length === 0 && fixed.length === 0) return null;
  return (
    <div className="ocr-hints">
      {lines.length > 0 && (
        <>
          <strong>{t("ocr.checkLines")}</strong>
          <ul>
            {lines.map((ln, i) => (
              <li key={i}>{ln}</li>
            ))}
          </ul>
        </>
      )}
      {fixed.length > 0 && (
        <>
          <strong>{t("ocr.autoFixed")}</strong>
          <p>{fixed.map(([a, b]) => `${a} → ${b}`).join(" · ")}</p>
        </>
      )}
    </div>
  );
}

function ReviewText({ t, quality, text, setText, onSubmit, busy }) {
  const poor = quality?.level === "poor";
  return (
    <Panel
      className={poor ? "panel-red" : "panel-amber"}
      title={poor ? t("ocr.poorTitle") : t("ocr.lowTitle")}
      subtitle={poor ? t("ocr.poorDesc") : t("ocr.lowDesc")}
      action={
        <span className={poor ? "pill pill-red" : "pill pill-amber"}>
          {poor ? t("docs.unreadableBadge") : t("docs.needsReviewBadge")}
        </span>
      }
    >
      {quality && quality.words_total > 0 && (
        <p className="fine-print ocr-meta">
          {t("ocr.readability")}: <strong>{quality.score}%</strong> ·{" "}
          {t("ocr.kept", { kept: quality.words_kept, total: quality.words_total })}
        </p>
      )}
      <OcrHints t={t} quality={quality} />
      <textarea
        className="ocr-text"
        value={text}
        rows={11}
        placeholder={t("ocr.placeholder")}
        onChange={(e) => setText(e.target.value)}
      />
      <ul className="ocr-tips">
        <li>{t("ocr.tip1")}</li>
        <li>{t("ocr.tip2")}</li>
        <li>{t("ocr.tip3")}</li>
      </ul>
      <button
        type="button"
        className="btn btn-primary btn-lg btn-block"
        onClick={onSubmit}
        disabled={busy || text.trim().length < 20}
      >
        {busy ? t("docs.analyzing") : t("ocr.explain")}
      </button>
    </Panel>
  );
}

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
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
      >
        <div className="upload-icon" aria-hidden="true">
          <UploadCloudIcon size={28} />
        </div>
        <h3>{t("docs.uploadTitle")}</h3>
        <p>{t("docs.uploadDesc")}</p>

        <label className={doc.uploading ? "btn btn-primary btn-lg disabled" : "btn btn-primary btn-lg"}>
          {t("docs.choose")}
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
            hidden
            disabled={doc.uploading}
            onChange={(e) => {
              doc.upload(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
        </label>

        {doc.selectedFile && (
          <div className="upload-selected-file">
            <FileTextIcon size={15} />
            <span>
              {t("docs.selectedFile")}: <strong>{doc.selectedFile.name}</strong> (
              {formatFileSize(doc.selectedFile.size)})
            </span>
          </div>
        )}

        {doc.uploading && (
          <div className="upload-progress" role="status" aria-live="polite">
            <div className="upload-progress-bar">
              <span />
            </div>
            <p>{t("docs.uploadingFile", { name: doc.selectedFile?.name || "" })}</p>
          </div>
        )}

        {doc.uploadError && !doc.uploading && (
          <div className="upload-error-box" role="alert">
            <AlertCircleIcon size={16} />
            <span>{doc.uploadError}</span>
          </div>
        )}

        <span className="upload-meta">
          {t("docs.drop")} · {t("docs.formats")}
        </span>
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
            <ReviewText
              t={t}
              quality={doc.viewing.quality}
              text={doc.viewing.text}
              setText={doc.setViewingText}
              onSubmit={doc.reanalyzeViewing}
              busy={doc.reanalyzing}
            />
          ) : (
            <ReportExplainer explanation={doc.viewing.explanation} />
          )}
        </div>
      )}

      {/* ---------- fresh upload: understand -> verify -> save ---------- */}
      {!doc.viewing && doc.analysis && (
        <div className="result-block">
          <div className="result-head">
            <div>
              <span className={`badge ${uploadBlocked ? "badge-amber" : ""}`}>
                {uploadBlocked ? t("docs.needsReviewBadge") : t("docs.aiAnalyzed")}
              </span>
              <h2>{doc.analysis.filename}</h2>
              {docType && (
                <p className="muted">
                  {t("docs.docType")}: <strong>{t(`docs.type.${docType}`)}</strong>
                </p>
              )}
            </div>
            <div className="steps">
              <span className={!uploadBlocked ? "step done" : "step active"}>{t("docs.step1")}</span>
              <span className={doc.confirmed ? "step done" : "step"}>{t("docs.step2")}</span>
            </div>
          </div>

          {uploadBlocked && (
            <ReviewText
              t={t}
              quality={doc.analysis.ocr_quality}
              text={doc.draftText}
              setText={doc.setDraftText}
              onSubmit={doc.reanalyzeUpload}
              busy={doc.reanalyzing}
            />
          )}

          {!uploadBlocked && doc.analysis?.extraction_method === "ocr" && (
            <Panel
              className="panel-amber"
              title={
                <span className="panel-title-inline">
                  <AlertTriangleIcon size={17} />
                  <span>{t("ocr.photoTitle")}</span>
                </span>
              }
              subtitle={t("ocr.photoDesc")}
            >
              <OcrHints t={t} quality={doc.analysis.ocr_quality} />
            </Panel>
          )}

          {!uploadBlocked && <ReportExplainer explanation={explanation} />}

          {/* ----- verify & save ----- */}
          {!uploadBlocked && (
            <Panel title={t("docs.verifyTitle")} subtitle={t("docs.verifyDesc")} className="verify-panel">
              <div className="verify-grid">
                {/* medicines */}
                <div className="verify-col">
                  <h4>
                    {t("docs.medicines")} <small>· {t("docs.reviewCorrect")}</small>
                  </h4>
                  {doc.plan.medicines.length === 0 && <p className="muted">{t("docs.noMeds")}</p>}

                  {doc.plan.medicines.map((med, i) => (
                    <div className="edit-card" key={i}>
                      <div className="form-grid">
                        <label>
                          <span>{t("docs.name")}</span>
                          <input
                            value={med.name}
                            placeholder={t("docs.medName")}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editMed(i, "name", e.target.value)}
                          />
                        </label>
                        <label>
                          <span>{t("docs.dosage")}</span>
                          <input
                            value={med.dosage}
                            placeholder={t("docs.dosageEx")}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editMed(i, "dosage", e.target.value)}
                          />
                        </label>
                        <label>
                          <span>{t("docs.schedule")}</span>
                          <input
                            value={med.schedule}
                            placeholder={t("docs.scheduleEx")}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editMed(i, "schedule", e.target.value)}
                          />
                        </label>
                        <label>
                          <span>{t("docs.duration")}</span>
                          <input
                            value={med.duration}
                            placeholder={t("docs.durationEx")}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editMed(i, "duration", e.target.value)}
                          />
                        </label>
                      </div>
                      {!doc.confirmed && (
                        <button
                          type="button"
                          className="btn-link danger"
                          onClick={() => doc.removeMed(i)}
                        >
                          {t("docs.removeMed")}
                        </button>
                      )}
                    </div>
                  ))}

                  {!doc.confirmed && (
                    <button type="button" className="btn btn-outline" onClick={doc.addMed}>
                      <PlusIcon size={15} />
                      <span>{t("docs.addMed")}</span>
                    </button>
                  )}
                </div>

                {/* follow-ups */}
                <div className="verify-col">
                  <h4>
                    {t("docs.followups")} <small>· {t("docs.reviewAppt")}</small>
                  </h4>
                  {doc.plan.followups.length === 0 && <p className="muted">{t("docs.noFu")}</p>}

                  {doc.plan.followups.map((fu, i) => (
                    <div className="edit-card" key={i}>
                      <div className="form-grid single">
                        <label>
                          <span>{t("docs.apptName")}</span>
                          <input
                            value={fu.title}
                            placeholder={t("docs.apptEx")}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editFu(i, "title", e.target.value)}
                          />
                        </label>
                        <label>
                          <span>{t("docs.date")}</span>
                          <input
                            type="date"
                            value={fu.date}
                            disabled={doc.confirmed}
                            onChange={(e) => doc.editFu(i, "date", e.target.value)}
                          />
                        </label>
                      </div>
                      {!doc.confirmed && (
                        <button
                          type="button"
                          className="btn-link danger"
                          onClick={() => doc.removeFu(i)}
                        >
                          {t("docs.removeFu")}
                        </button>
                      )}
                    </div>
                  ))}

                  {!doc.confirmed && (
                    <button type="button" className="btn btn-outline" onClick={doc.addFu}>
                      <PlusIcon size={15} />
                      <span>{t("docs.addFu")}</span>
                    </button>
                  )}
                </div>
              </div>

              {doc.plan.instructions?.length > 0 && (
                <div className="verify-instructions">
                  <h4>
                    {t("docs.instructions")} <small>· {t("docs.instructionsSub")}</small>
                  </h4>
                  <ul>
                    {doc.plan.instructions.map((instr, idx) => (
                      <li key={idx}>{instr}</li>
                    ))}
                  </ul>
                </div>
              )}

              {!doc.confirmed ? (
                <button
                  type="button"
                  className="btn btn-primary btn-lg btn-block"
                  onClick={doc.confirm}
                  disabled={doc.saving}
                >
                  <CheckCircleIcon size={17} />
                  <span>{doc.saving ? t("docs.saving") : t("docs.save")}</span>
                </button>
              ) : (
                <div className="notice notice-green">
                  <strong>{t("docs.confirmedTitle")}</strong>
                  <p>{t("docs.confirmedDesc")}</p>
                </div>
              )}
            </Panel>
          )}
        </div>
      )}

      {/* ---------- history ---------- */}
      <Panel title={t("docs.historyTitle")} subtitle={t("docs.historySub")}>
        {documents.length === 0 ? (
          <EmptyState icon={<FileTextIcon size={28} />} title={t("docs.noDocs")} />
        ) : (
          <div className="doc-list">
            {documents.map((item) => (
              <div className="doc-row" key={item.id}>
                <div className="doc-icon" aria-hidden="true">
                  <FileTextIcon size={20} />
                </div>
                <div className="doc-name">
                  <strong>{item.filename}</strong>
                  <p>{t("docs.analyzedBy")}</p>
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
