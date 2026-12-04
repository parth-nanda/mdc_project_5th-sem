import { useEffect, useState } from "react";
import { useLang } from "../useLang";
import { formatDate } from "../lib";
import {
  AlertTriangleIcon,
  BanIcon,
  BuildingIcon,
  CalendarIcon,
  CheckCircleIcon,
  FileTextIcon,
  InfoIcon,
  PillIcon,
  SquareStopIcon,
  StethoscopeIcon,
  Volume2Icon,
} from "./Icons";

/** Text that is read aloud by the "Read Aloud" button */
function buildSpeech(data, t) {
  const parts = [t("exp.title") + ".", data.summary];

  if (data.medicines?.length) {
    parts.push(t("exp.meds") + ".");
    data.medicines.forEach((m) => {
      parts.push(
        [m.name, m.dosage, m.schedule, m.duration, m.purpose].filter(Boolean).join(", ") + "."
      );
    });
  }
  if (data.dos?.length) parts.push(t("exp.doTitle") + ".", ...data.dos);
  if (data.donts?.length) parts.push(t("exp.avoidTitle") + ".", ...data.donts);
  if (data.warning_signs?.length) parts.push(t("exp.warnTitle") + ".", ...data.warning_signs);

  return parts.filter(Boolean).join(" ");
}

export default function ReportExplainer({ explanation }) {
  const { lang, t } = useLang();
  const [speakingKey, setSpeakingKey] = useState(null);
  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;

  const data = explanation?.[lang];
  const currentKey = `${lang}:${data?.summary || ""}`;
  const speaking = speakingKey === currentKey;

  useEffect(() => {
    return () => {
      if (canSpeak) window.speechSynthesis.cancel();
    };
  }, [canSpeak, lang, explanation]);

  if (!data) return null;

  function toggleSpeech() {
    if (!canSpeak) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeakingKey(null);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(buildSpeech(data, t));
    utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
    utterance.rate = 0.92;
    utterance.onend = () => setSpeakingKey(null);
    utterance.onerror = () => setSpeakingKey(null);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    setSpeakingKey(currentKey);
  }

  const patient = data.patient || {};
  const original = new Set(data.original_only || []);
  const nothingFound = explanation.found_anything === false;

  return (
    <div className="explainer">
      {/* ---------- header + summary ---------- */}
      <div className="explainer-head">
        <div className="explainer-head-top">
          <h2>
            <FileTextIcon size={20} className="inline-icon" />
            <span>{t("exp.title")}</span>
          </h2>
          {canSpeak && (
            <button type="button" className="listen-btn" onClick={toggleSpeech}>
              {speaking ? (
                <>
                  <SquareStopIcon size={15} />
                  <span>{t("exp.stop")}</span>
                </>
              ) : (
                <>
                  <Volume2Icon size={15} />
                  <span>{t("exp.listen")}</span>
                </>
              )}
            </button>
          )}
        </div>

        {data.summary && <p className="explainer-summary">{data.summary}</p>}

        <div className="chip-row">
          {patient.age && (
            <span className="chip">
              {t("exp.age")}: {patient.age}
            </span>
          )}
          {patient.hospital && (
            <span className="chip">
              <BuildingIcon size={14} />
              <span>{patient.hospital}</span>
            </span>
          )}
          {patient.doctor && (
            <span className="chip">
              <StethoscopeIcon size={14} />
              <span>{patient.doctor}</span>
            </span>
          )}
          {patient.admission_date && patient.discharge_date && (
            <span className="chip">
              <CalendarIcon size={14} />
              <span>
                {patient.admission_date} — {patient.discharge_date}
              </span>
            </span>
          )}
        </div>
      </div>

      {nothingFound && (
        <div className="notice notice-amber">
          <strong>{t("exp.notFound")}</strong>
          <p>{t("exp.notFoundHint")}</p>
        </div>
      )}

      {/* ---------- warning signs ---------- */}
      {data.warning_signs?.length > 0 && (
        <div className="warn-box">
          <div className="warn-title">
            <AlertTriangleIcon size={19} />
            <span>{t("exp.warnTitle")}</span>
          </div>
          <p>{t("exp.warnDesc")}</p>
          <ul>
            {data.warning_signs.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* ---------- diagnosis ---------- */}
      {(data.diagnosis?.length > 0 || data.diagnosis_text) && (
        <section className="exp-section">
          <h3>
            <StethoscopeIcon size={18} className="inline-icon" />
            <span>{t("exp.whatHappened")}</span>
          </h3>
          {data.diagnosis?.map((item) => (
            <div className="exp-card" key={item.term}>
              <strong>{item.term}</strong>
              <p>{item.meaning}</p>
            </div>
          ))}
          {data.diagnosis_text && (
            <p className="exp-quote">
              {t("exp.reportSays")}: “{data.diagnosis_text}”
            </p>
          )}
        </section>
      )}

      {/* ---------- medicines ---------- */}
      {data.medicines?.length > 0 && (
        <section className="exp-section">
          <h3>
            <PillIcon size={18} className="inline-icon" />
            <span>{t("exp.meds")}</span>
          </h3>
          <p className="exp-hint">{t("exp.medsHint")}</p>
          <div className="exp-med-grid">
            {data.medicines.map((med, index) => (
              <div className="exp-med" key={`${med.name}-${index}`}>
                <div className="exp-med-top">
                  <strong>{med.name}</strong>
                  {med.dosage && <span className="dose-pill">{med.dosage}</span>}
                </div>

                {med.schedule && (
                  <div className="exp-row">
                    <span>{t("exp.when")}</span>
                    {med.schedule}
                  </div>
                )}
                {med.duration && (
                  <div className="exp-row">
                    <span>{t("exp.howLong")}</span>
                    {med.duration}
                  </div>
                )}
                <div className="exp-row">
                  <span>{t("exp.forWhat")}</span>
                  {med.purpose || <em>{t("exp.unknownMed")}</em>}
                </div>
                {med.tip && (
                  <div className="exp-tip">
                    <InfoIcon size={14} className="inline-icon" />
                    <span>{med.tip}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* ---------- appointments ---------- */}
      {data.followups?.length > 0 && (
        <section className="exp-section">
          <h3>
            <CalendarIcon size={18} className="inline-icon" />
            <span>{t("exp.appts")}</span>
          </h3>
          {data.followups.map((item, index) => (
            <div className="exp-appt" key={`${item.title}-${index}`}>
              <div className="exp-appt-date">
                {item.date ? formatDate(item.date, lang) : "—"}
              </div>
              <div>
                <strong>{item.title}</strong>
                {item.approximate && <p className="exp-hint">{t("exp.apptApprox")}</p>}
              </div>
            </div>
          ))}
        </section>
      )}

      {/* ---------- do / avoid ---------- */}
      {(data.dos?.length > 0 || data.donts?.length > 0) && (
        <div className="do-dont">
          {data.dos?.length > 0 && (
            <div className="do-box">
              <h3>
                <CheckCircleIcon size={17} className="inline-icon" />
                <span>{t("exp.doTitle")}</span>
              </h3>
              <ul>
                {data.dos.map((item) => (
                  <li key={item}>
                    {item}
                    {lang === "hi" && original.has(item) && (
                      <em className="orig-tag">{t("exp.originalOnly")}</em>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.donts?.length > 0 && (
            <div className="dont-box">
              <h3>
                <BanIcon size={17} className="inline-icon" />
                <span>{t("exp.avoidTitle")}</span>
              </h3>
              <ul>
                {data.donts.map((item) => (
                  <li key={item}>
                    {item}
                    {lang === "hi" && original.has(item) && (
                      <em className="orig-tag">{t("exp.originalOnly")}</em>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <p className="disclaimer">{data.disclaimer}</p>
    </div>
  );
}
