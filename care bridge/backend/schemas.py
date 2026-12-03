from pydantic import BaseModel
from datetime import date as date_type
from typing import Optional


# =========================
# AUTHENTICATION
# =========================

class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    role: str = "patient"


class UserLogin(BaseModel):
    email: str
    password: str


# =========================
# MEDICINES
# =========================

class MedicineCreate(BaseModel):
    name: str
    dosage: Optional[str] = None
    schedule: Optional[str] = None


# =========================
# RECOVERY
# =========================

class RecoveryCreate(BaseModel):
    date: date_type
    pain: Optional[int] = None
    temperature: Optional[str] = None
    energy: Optional[int] = None
    medicine_taken: bool = False


# =========================
# FOLLOW-UPS
# =========================

class FollowUpCreate(BaseModel):
    title: str
    date: Optional[date_type] = None


# =========================
# DOCUMENTS
# =========================

class DocumentResponse(BaseModel):
    id: int
    filename: str
    extracted_text: Optional[str] = None