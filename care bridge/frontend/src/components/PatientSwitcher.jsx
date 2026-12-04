/** Header dropdown: a caregiver picks which patient they are viewing. */
export default function PatientSwitcher({ app }) {
  const { t, user, authorizedPatients, selectedPatientId, selectCaregiverPatient } = app;
  if (user?.role !== "caregiver" || authorizedPatients.length === 0) return null;

  return (
    <label className="patient-switch">
      <span>{t("switch.viewing")}</span>
      <select
        value={selectedPatientId || ""}
        disabled={authorizedPatients.length === 1}
        onChange={(e) => selectCaregiverPatient(Number(e.target.value))}
        aria-label={t("switch.viewing")}
      >
        {authorizedPatients.map((item) => (
          <option key={item.patient_id} value={item.patient_id}>
            {item.name}
          </option>
        ))}
      </select>
    </label>
  );
}
