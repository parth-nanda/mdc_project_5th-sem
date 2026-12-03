# from fastapi import APIRouter, Depends, HTTPException
# from sqlalchemy.orm import Session

# from database import get_db
# from models import User


# router = APIRouter(prefix="/patients", tags=["Patients"])


# @router.get("/{user_id}")
# def get_patient(user_id: int, db: Session = Depends(get_db)):

#     patient = db.query(User).filter(
#         User.id == user_id,
#         User.role == "patient"
#     ).first()

#     if not patient:
#         raise HTTPException(
#             status_code=404,
#             detail="Patient not found"
#         )

#     return {
#         "id": patient.id,
#         "name": patient.name,
#         "email": patient.email,
#         "role": patient.role
#     }
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import User


router = APIRouter(
    prefix="/patients",
    tags=["Patients"]
)


@router.get("/")
def get_all_patients(
    db: Session = Depends(get_db)
):
    patients = db.query(User).filter(
        User.role == "patient"
    ).all()

    return [
        {
            "id": patient.id,
            "name": patient.name,
            "email": patient.email,
            "role": patient.role
        }
        for patient in patients
    ]


@router.get("/{user_id}")
def get_patient(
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

    return {
        "id": patient.id,
        "name": patient.name,
        "email": patient.email,
        "role": patient.role
    }