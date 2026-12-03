from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import FollowUp, User
from schemas import FollowUpCreate
from agents.followup_agent import analyze_followups


router = APIRouter(
    prefix="/followups",
    tags=["Follow-ups"]
)


# Add follow-up
@router.post("/{user_id}")
def add_followup(
    user_id: int,
    followup: FollowUpCreate,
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

    new_followup = FollowUp(
        user_id=user_id,
        title=followup.title,
        date=followup.date,
        completed=False
    )

    db.add(new_followup)
    db.commit()
    db.refresh(new_followup)

    return {
        "message": "Follow-up added successfully",
        "followup_id": new_followup.id,
        "title": new_followup.title,
        "date": new_followup.date,
        "completed": new_followup.completed
    }


# Get follow-ups + Follow-up Agent analysis
@router.get("/{user_id}")
def get_followups(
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

    followups = db.query(FollowUp).filter(
        FollowUp.user_id == user_id
    ).order_by(
        FollowUp.date.asc()
    ).all()

    analysis = analyze_followups(followups)

    return {
        "patient_id": user_id,
        "total_followups": len(followups),
        "followups": followups,
        "analysis": analysis
    }


# Complete follow-up
@router.put("/{followup_id}/complete")
def complete_followup(
    followup_id: int,
    db: Session = Depends(get_db)
):

    followup = db.query(FollowUp).filter(
        FollowUp.id == followup_id
    ).first()

    if not followup:
        raise HTTPException(
            status_code=404,
            detail="Follow-up not found"
        )

    followup.completed = True

    db.commit()
    db.refresh(followup)

    # Get all follow-ups of this patient
    followups = db.query(FollowUp).filter(
        FollowUp.user_id == followup.user_id
    ).all()

    # Run Follow-up Agent
    analysis = analyze_followups(followups)

    return {
        "message": "Follow-up completed",
        "followup_id": followup.id,
        "completed": followup.completed,
        "analysis": analysis
    }