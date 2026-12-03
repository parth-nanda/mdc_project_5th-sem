from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import RecoveryCheckin, User
from schemas import RecoveryCreate
from agents.recovery_agent import analyze_recovery


router = APIRouter(
    prefix="/recovery",
    tags=["Recovery"]
)


# Add daily recovery check-in
@router.post("/{user_id}")
def add_recovery_checkin(
    user_id: int,
    recovery: RecoveryCreate,
    db: Session = Depends(get_db)
):

    patient = db.query(User).filter(
        User.id == user_id,
        User.role == "patient"
    ).first()

    if not patient:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    checkin = RecoveryCheckin(
        user_id=user_id,
        date=recovery.date,
        pain=recovery.pain,
        temperature=recovery.temperature,
        energy=recovery.energy,
        medicine_taken=recovery.medicine_taken
    )

    db.add(checkin)
    db.commit()
    db.refresh(checkin)

    # Get all recovery data
    checkins = db.query(RecoveryCheckin).filter(
        RecoveryCheckin.user_id == user_id
    ).order_by(
        RecoveryCheckin.date.asc()
    ).all()

    # Analyze using Recovery Agent
    analysis = analyze_recovery(checkins)

    return {
        "message": "Recovery check-in saved successfully",
        "checkin_id": checkin.id,
        "analysis": analysis
    }


# Get recovery history + latest analysis
@router.get("/{user_id}")
def get_recovery_history(
    user_id: int,
    db: Session = Depends(get_db)
):

    patient = db.query(User).filter(
        User.id == user_id,
        User.role == "patient"
    ).first()

    if not patient:
        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    checkins = db.query(RecoveryCheckin).filter(
        RecoveryCheckin.user_id == user_id
    ).order_by(
        RecoveryCheckin.date.asc()
    ).all()

    analysis = analyze_recovery(checkins)

    return {
        "patient_id": user_id,
        "total_checkins": len(checkins),
        "recovery_data": checkins,
        "analysis": analysis
    }