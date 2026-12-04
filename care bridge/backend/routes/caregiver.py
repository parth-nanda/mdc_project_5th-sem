from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import (
    User,
    RecoveryCheckin,
    Medicine,
    FollowUp,
    CaregiverPatient,
)
from agents.coordinator_graph import care_graph
from agents.report_explainer import medicine_to_dict
from auth_dependency import (
    get_current_user,
    require_caregiver,
    require_patient
)

router = APIRouter(
    prefix="/caregiver",
    tags=["Caregiver"],
)


@router.post("/request/{patient_id}")
def request_patient_access(
    patient_id: int,
    current_user=Depends(require_caregiver),
    db: Session = Depends(get_db),
):
    caregiver_id = current_user["user_id"]

    patient = db.query(User).filter(
        User.id == patient_id,
        User.role == "patient",
    ).first()

    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    existing = db.query(CaregiverPatient).filter(
        CaregiverPatient.caregiver_id == caregiver_id,
        CaregiverPatient.patient_id == patient_id,
    ).first()

    if existing:
        if existing.status == "active":
            raise HTTPException(
                status_code=400,
                detail="Caregiver is already authorized",
            )
        if existing.status == "pending":
            raise HTTPException(
                status_code=400,
                detail="Access request is already pending",
            )
        existing.status = "pending"
    else:
        db.add(
            CaregiverPatient(
                caregiver_id=caregiver_id,
                patient_id=patient_id,
                status="pending",
            )
        )

    db.commit()

    return {
        "message": "Access request sent successfully",
        "caregiver_id": caregiver_id,
        "patient_id": patient_id,
        "status": "pending",
    }


@router.get("/requests")
def get_patient_requests(
    current_user=Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient_id = current_user["user_id"]

    requests = db.query(CaregiverPatient).filter(
        CaregiverPatient.patient_id == patient_id,
        CaregiverPatient.status == "pending",
    ).all()

    result = []

    for request in requests:
        caregiver = db.query(User).filter(
            User.id == request.caregiver_id,
            User.role == "caregiver",
        ).first()

        if caregiver:
            result.append({
                "request_id": request.id,
                "caregiver_id": caregiver.id,
                "caregiver_name": caregiver.name,
                "caregiver_email": caregiver.email,
                "status": request.status,
            })

    return {
        "patient_id": patient_id,
        "requests": result,
    }


@router.get("/authorized")
def get_authorized_caregivers(
    current_user=Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient_id = current_user["user_id"]

    relationships = db.query(CaregiverPatient).filter(
        CaregiverPatient.patient_id == patient_id,
        CaregiverPatient.status == "active",
    ).all()

    caregivers = []
    for rel in relationships:
        caregiver = db.query(User).filter(
            User.id == rel.caregiver_id,
            User.role == "caregiver",
        ).first()
        if caregiver:
            caregivers.append({
                "request_id": rel.id,
                "caregiver_id": caregiver.id,
                "caregiver_name": caregiver.name,
                "caregiver_email": caregiver.email,
                "status": rel.status,
            })

    return {
        "patient_id": patient_id,
        "caregivers": caregivers,
    }


@router.get("/my-requests")
def get_caregiver_sent_requests(
    current_user=Depends(require_caregiver),
    db: Session = Depends(get_db),
):
    caregiver_id = current_user["user_id"]

    relationships = db.query(CaregiverPatient).filter(
        CaregiverPatient.caregiver_id == caregiver_id,
    ).all()

    items = []
    for rel in relationships:
        patient = db.query(User).filter(
            User.id == rel.patient_id,
            User.role == "patient",
        ).first()
        if patient:
            items.append({
                "request_id": rel.id,
                "patient_id": patient.id,
                "patient_name": patient.name,
                "patient_email": patient.email,
                "status": rel.status,
            })

    return {
        "caregiver_id": caregiver_id,
        "requests": items,
    }


@router.put("/approve/{request_id}")
def approve_caregiver(
    request_id: int,
    current_user=Depends(require_patient),
    db: Session = Depends(get_db),
):
    relationship = db.query(CaregiverPatient).filter(
        CaregiverPatient.id == request_id,
        CaregiverPatient.patient_id == current_user["user_id"],
        CaregiverPatient.status == "pending",
    ).first()

    if not relationship:
        raise HTTPException(
            status_code=404,
            detail="Pending access request not found",
        )

    relationship.status = "active"
    db.commit()
    db.refresh(relationship)

    return {
        "message": "Caregiver authorized successfully",
        "request_id": relationship.id,
        "caregiver_id": relationship.caregiver_id,
        "patient_id": relationship.patient_id,
        "status": relationship.status,
    }


@router.put("/revoke/{request_id}")
def revoke_caregiver(
    request_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    relationship = db.query(CaregiverPatient).filter(
        CaregiverPatient.id == request_id,
    ).first()

    if not relationship:
        raise HTTPException(
            status_code=404,
            detail="Caregiver relationship not found",
        )

    user_id = current_user["user_id"]

    if user_id not in (relationship.caregiver_id, relationship.patient_id):
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to revoke this relationship",
        )

    relationship.status = "revoked"
    db.commit()
    db.refresh(relationship)

    return {
        "message": "Caregiver access revoked",
        "request_id": relationship.id,
        "status": relationship.status,
    }


@router.get("/patients")
def get_authorized_patients(
    current_user=Depends(require_caregiver),
    db: Session = Depends(get_db),
):
    caregiver_id = current_user["user_id"]

    relationships = db.query(CaregiverPatient).filter(
        CaregiverPatient.caregiver_id == caregiver_id,
        CaregiverPatient.status == "active",
    ).all()

    patients = []

    for relationship in relationships:
        patient = db.query(User).filter(
            User.id == relationship.patient_id,
            User.role == "patient",
        ).first()

        if patient:
            patients.append({
                "patient_id": patient.id,
                "name": patient.name,
                "email": patient.email,
                "relationship_id": relationship.id,
            })

    return {
        "caregiver_id": caregiver_id,
        "patients": patients,
    }


@router.get("/patient/{patient_id}")
def get_caregiver_dashboard(
    patient_id: int,
    current_user=Depends(require_caregiver),
    db: Session = Depends(get_db),
):
    caregiver_id = current_user["user_id"]

    patient = db.query(User).filter(
        User.id == patient_id,
        User.role == "patient",
    ).first()

    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    relationship = db.query(CaregiverPatient).filter(
        CaregiverPatient.caregiver_id == caregiver_id,
        CaregiverPatient.patient_id == patient_id,
        CaregiverPatient.status == "active",
    ).first()

    if not relationship:
        raise HTTPException(
            status_code=403,
            detail="Caregiver is not authorized to view this patient",
        )

    checkins = db.query(RecoveryCheckin).filter(
        RecoveryCheckin.user_id == patient_id,
    ).order_by(
        RecoveryCheckin.date.asc(),
    ).all()

    medicines = db.query(Medicine).filter(
        Medicine.user_id == patient_id,
    ).all()

    followups = db.query(FollowUp).filter(
        FollowUp.user_id == patient_id,
    ).all()

    initial_state = {
        "checkins": checkins,
        "medicines": medicines,
        "followups": followups,
        "recovery_analysis": {},
        "medication_analysis": {},
        "followup_analysis": {},
        "coordination": {},
    }

    result = care_graph.invoke(initial_state)

    return {
        "patient": {
            "id": patient.id,
            "name": patient.name,
            "email": patient.email,
        },
        "recovery": {
            "data": checkins,
            "analysis": result["recovery_analysis"],
        },
        "medication": {
            "data": [medicine_to_dict(m) for m in medicines],
            "analysis": result["medication_analysis"],
        },
        "followups": {
            "data": followups,
            "analysis": result["followup_analysis"],
        },
        "care_coordination": result["coordination"],
        "agent_workflow": [
            "Recovery Agent",
            "Medication Agent",
            "Follow-up Agent",
            "Care Coordinator",
        ],
    }
