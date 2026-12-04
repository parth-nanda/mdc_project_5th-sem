from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import os
import re

from fastapi import APIRouter, Depends, HTTPException
from jose import jwt
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_dependency import ALGORITHM, SECRET_KEY
from database import get_db
from models import User
from schemas import UserCreate, UserLogin

router = APIRouter(prefix="/auth", tags=["Authentication"])

PBKDF2_ROUNDS = 200_000
TOKEN_EXPIRE_HOURS = 24
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    """Salted PBKDF2-SHA256 using only Python's standard library
    (no bcrypt / passlib, so no version-mismatch errors on Windows)."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return "pbkdf2_sha256${}${}${}".format(
        PBKDF2_ROUNDS,
        base64.b64encode(salt).decode(),
        base64.b64encode(digest).decode(),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds, salt_b64, digest_b64 = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(rounds)
        )
        return hmac.compare_digest(digest, base64.b64decode(digest_b64))
    except Exception:
        return False  # old bcrypt accounts or damaged value: please sign up again


@router.post("/signup")
def signup(user: UserCreate, db: Session = Depends(get_db)):
    name = (user.name or "").strip()
    email = (user.email or "").strip().lower()
    password = user.password or ""
    role = (user.role or "patient").strip().lower()

    if not name:
        raise HTTPException(status_code=400, detail="Full name is required")
    if not email or not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address")
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    if role not in ("patient", "caregiver"):
        raise HTTPException(status_code=400, detail="Role must be patient or caregiver")

    existing_user = (
        db.query(User)
        .filter(func.lower(User.email) == email)
        .first()
    )

    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    hashed_password = hash_password(password)

    new_user = User(
        name=name,
        email=email,
        password=hashed_password,
        role=role,
    )

    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email already registered")
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user_id": new_user.id,
        "name": new_user.name,
        "email": new_user.email,
        "role": new_user.role,
    }


@router.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    email_raw = (user.email or "").strip()
    email_lower = email_raw.lower()
    password = user.password or ""

    if not email_lower or not password:
        raise HTTPException(status_code=400, detail="Email and password are required")

    # Try exact match first, then case-insensitive match so legacy mixed-case accounts work
    db_user = db.query(User).filter(User.email == email_raw).first()
    if not db_user:
        db_user = (
            db.query(User)
            .filter(func.lower(User.email) == email_lower)
            .first()
        )

    if not db_user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    expires_at = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRE_HOURS)

    token = jwt.encode(
        {
            "user_id": db_user.id,
            "role": db_user.role,
            "exp": expires_at,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "name": db_user.name,
            "email": db_user.email,
            "role": db_user.role,
        },
    }
