import { EmptyState } from "../components/common";

export default function Medicines({ app }) {
  const { t, lang, medicines, markTaken, go } = app;

  return (
    <div className="content">
      <div className="page-title"><p>{t("meds.subtitle")}</p></div>

      {medicines.length === 0 ? (
        <EmptyState
          icon="💊" title={t("meds.empty")} hint={t("meds.emptyHint")}
          action={<button type="button" className="btn btn-primary" onClick={() => go("Documents")}>{t("dash.uploadCta")}</button>}
        />
      ) : (
        <div className="medicine-grid">
          {medicines.map((med) => (
            <div className={med.taken ? "medicine-card done" : "medicine-card"} key={med.id}>
              <div className="medicine-icon" aria-hidden="true">💊</div>
              <div className="medicine-info">
                <h3>{med.name}</h3>
                <p className="dose">{med.dosage || t("meds.dosageNone")}</p>
                <span>{med[`schedule_${lang}`] || med.schedule || t("meds.scheduleNone")}</span>
              </div>
              <div className="medicine-action">
                {med.taken ? (
                  <span className="pill pill-green">{t("common.takenTick")}</span>
                ) : (
                  <button type="button" className="btn btn-primary" onClick={() => markTaken(med.id)}>
                    {t("common.markTaken")}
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
