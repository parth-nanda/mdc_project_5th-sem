import { formatDate } from "../lib";
import { EmptyState } from "../components/common";

export default function Followups({ app }) {
  const { t, lang, followups, completeFollowup, go } = app;

  return (
    <div className="content">
      <div className="page-title"><p>{t("fu.subtitle")}</p></div>

      {followups.length === 0 ? (
        <EmptyState
          icon="📅" title={t("fu.empty")} hint={t("fu.emptyHint")}
          action={<button type="button" className="btn btn-primary" onClick={() => go("Documents")}>{t("dash.uploadCta")}</button>}
        />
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
                <span className="pill pill-green">{t("common.completedTick")}</span>
              ) : (
                <button type="button" className="btn btn-primary" onClick={() => completeFollowup(item.id)}>
                  {t("common.complete")}
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
