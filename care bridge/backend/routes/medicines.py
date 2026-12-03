from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Medicine, User
from schemas import MedicineCreate
from agents.medication_agent import analyze_medications
from agents.report_explainer import medicine_to_dict


router = APIRouter(
    prefix="/medicines",
    tags=["Medicines"]
)


# Add medicine
@router.post("/{user_id}")
def add_medicine(
    user_id: int,
    medicine: MedicineCreate,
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

    new_medicine = Medicine(
        user_id=user_id,
        name=medicine.name,
        dosage=medicine.dosage,
        schedule=medicine.schedule,
        taken=False
    )

    db.add(new_medicine)
    db.commit()
    db.refresh(new_medicine)

    return {
        "message": "Medicine added successfully",
        "medicine_id": new_medicine.id,
        "name": new_medicine.name,
        "dosage": new_medicine.dosage,
        "schedule": new_medicine.schedule,
        "taken": new_medicine.taken
    }


# Get medicines + Medication Agent analysis
@router.get("/{user_id}")
def get_medicines(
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

    medicines = db.query(Medicine).filter(
        Medicine.user_id == user_id
    ).all()

    analysis = analyze_medications(medicines)

    return {
        "patient_id": user_id,
        "total_medicines": len(medicines),
        "medicines": [medicine_to_dict(m) for m in medicines],
        "analysis": analysis
    }


# Mark medicine as taken
@router.put("/{medicine_id}/taken")
def mark_medicine_taken(
    medicine_id: int,
    db: Session = Depends(get_db)
):

    medicine = db.query(Medicine).filter(
        Medicine.id == medicine_id
    ).first()

    if not medicine:
        raise HTTPException(
            status_code=404,
            detail="Medicine not found"
        )

    medicine.taken = True

    db.commit()
    db.refresh(medicine)

    # Get all medicines of this patient
    medicines = db.query(Medicine).filter(
        Medicine.user_id == medicine.user_id
    ).all()

    # Run Medication Agent
    analysis = analyze_medications(medicines)

    return {
        "message": "Medicine marked as taken",
        "medicine_id": medicine.id,
        "taken": medicine.taken,
        "analysis": analysis
    }