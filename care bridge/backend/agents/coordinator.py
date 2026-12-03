def coordinate_care(
    recovery_analysis,
    medication_analysis,
    followup_analysis
):
    """
    Central Care Coordinator.

    Combines the outputs of:
    - Recovery Agent
    - Medication Agent
    - Follow-up Agent
    """

    alerts = []
    summary = []

    # ==========================================
    # RECOVERY
    # ==========================================

    recovery_status = recovery_analysis.get("status")

    if recovery_status == "attention":
        alerts.append(
            "Recovery data shows a change that needs attention."
        )

    elif recovery_status == "improving":
        summary.append(
            "Recovery trend is improving."
        )

    elif recovery_status == "stable":
        summary.append(
            "Recovery trend appears stable."
        )

    elif recovery_status == "monitoring":
        summary.append(
            "Recovery monitoring has started."
        )

    # ==========================================
    # MEDICATION
    # ==========================================

    medication_status = medication_analysis.get("status")

    if medication_status == "attention":
        alerts.append(
            "Medication adherence needs attention."
        )

    elif medication_status == "moderate":
        summary.append(
            "Most medicines are being taken as scheduled."
        )

    elif medication_status == "good":
        summary.append(
            "Medication adherence is good."
        )

    elif medication_status == "no_data":
        summary.append(
            "No medication data is currently available."
        )

    # ==========================================
    # FOLLOW-UPS
    # ==========================================

    followup_status = followup_analysis.get("status")

    if followup_status == "attention":
        alerts.append(
            "Pending follow-up tasks require attention."
        )

    elif followup_status == "pending":
        summary.append(
            "Some follow-up tasks are still pending."
        )

    elif followup_status == "complete":
        summary.append(
            "All follow-up tasks are completed."
        )

    elif followup_status == "no_data":
        summary.append(
            "No follow-up data is currently available."
        )

    # ==========================================
    # OVERALL STATUS
    # ==========================================

    if alerts:
        overall_status = "attention"
    else:
        overall_status = "stable"

    return {
        "agent": "Care Coordinator",
        "status": overall_status,
        "overall_status": overall_status,
        "alerts": alerts,
        "summary": summary,
        "message": (
            "Care coordination analysis completed. "
            "This system provides coordination support "
            "and does not diagnose or prescribe treatment."
        )
    }