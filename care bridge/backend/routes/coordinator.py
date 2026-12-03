from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import User, RecoveryCheckin, Medicine, FollowUp
from auth_dependency import require_patient

router = APIRouter(prefix="/coordinator", tags=["Care Coordinator"])


@router.get("/{patient_id}")
def coordinator(
    patient_id: int,
    current_user=Depends(require_patient),
    db: Session = Depends(get_db)
):
    # Security check
    if current_user["user_id"] != patient_id:
        return {
            "status": "error",
            "message": "Unauthorized patient access"
        }

    # -------------------------
    # RECOVERY AGENT
    # -------------------------

    recovery_data = (
        db.query(RecoveryCheckin)
        .filter(RecoveryCheckin.user_id == patient_id)
        .order_by(RecoveryCheckin.date.desc())
        .all()
    )

    recovery_status = "stable"
    recovery_message = "No significant recovery change detected."
    pain_change = 0
    energy_change = 0

    if len(recovery_data) >= 2:

        latest = recovery_data[0]
        previous = recovery_data[1]

        if latest.pain is not None and previous.pain is not None:
            pain_change = latest.pain - previous.pain

        if latest.energy is not None and previous.energy is not None:
            energy_change = latest.energy - previous.energy

        if pain_change >= 2 or energy_change <= -2:
            recovery_status = "attention"
            recovery_message = (
                "Recovery data shows a change that needs attention."
            )

        elif pain_change <= -2 or energy_change >= 2:
            recovery_status = "improving"
            recovery_message = (
                "Recovery indicators are showing improvement."
            )

    recovery_agent = {
        "agent": "Recovery Agent",
        "status": recovery_status,
        "message": recovery_message,
        "pain_change": pain_change,
        "energy_change": energy_change
    }

    # -------------------------
    # MEDICATION AGENT
    # -------------------------

    medicines = (
        db.query(Medicine)
        .filter(Medicine.user_id == patient_id)
        .all()
    )

    total_medicines = len(medicines)
    medicines_taken = sum(
        1 for medicine in medicines
        if medicine.taken
    )

    if total_medicines == 0:
        medication_status = "no_data"
        medication_message = "No medicines are currently recorded."
    elif medicines_taken == total_medicines:
        medication_status = "good"
        medication_message = "All recorded medicines are marked as taken."
    else:
        medication_status = "attention"
        medication_message = (
            f"{total_medicines - medicines_taken} medicine(s) "
            "are not marked as taken."
        )

    medication_agent = {
        "agent": "Medication Agent",
        "status": medication_status,
        "message": medication_message,
        "total": total_medicines,
        "taken": medicines_taken
    }

    # -------------------------
    # FOLLOW-UP AGENT
    # -------------------------

    followups = (
        db.query(FollowUp)
        .filter(FollowUp.user_id == patient_id)
        .all()
    )

    total_followups = len(followups)

    pending_followups = sum(
        1 for followup in followups
        if not followup.completed
    )

    completed_followups = total_followups - pending_followups

    if pending_followups > 0:
        followup_status = "attention"
        followup_message = (
            f"{pending_followups} follow-up task(s) are pending."
        )
    else:
        followup_status = "good"
        followup_message = "All follow-up tasks are completed."

    followup_agent = {
        "agent": "Follow-up Agent",
        "status": followup_status,
        "message": followup_message,
        "total": total_followups,
        "pending": pending_followups,
        "completed": completed_followups
    }

    # -------------------------
    # CARE COORDINATOR
    # -------------------------

    needs_attention = (
        recovery_status == "attention"
        or medication_status == "attention"
        or followup_status == "attention"
    )

    if needs_attention:

        coordinator_status = "attention"

        coordinator_alert = (
            "Some patient care information needs attention."
        )

        coordinator_summary = (
            "The Care Coordinator reviewed recovery, medication "
            "and follow-up information and detected items that "
            "may require attention."
        )

    else:

        coordinator_status = "stable"

        coordinator_alert = "No immediate coordination alerts."

        coordinator_summary = (
            "The Care Coordinator reviewed the available patient "
            "information and found no immediate coordination concerns."
        )

    return {
        "status": "success",

        "coordinator": {
            "agent": "Care Coordinator",
            "status": coordinator_status,
            "alert": coordinator_alert,
            "summary": coordinator_summary
        },

        "agents": {
            "recovery": recovery_agent,
            "medication": medication_agent,
            "followup": followup_agent
        }
    }