
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import Base, engine
import models

from routes.auth import router as auth_router
from routes.patients import router as patient_router
from routes.documents import router as document_router
from routes.medicines import router as medicine_router
from routes.recovery import router as recovery_router
from routes.followups import router as followup_router
from routes.coordinator import router as coordinator_router
from routes.caregiver import router as caregiver_router


# =========================================================
# DATABASE
# =========================================================

Base.metadata.create_all(bind=engine)


# =========================================================
# FASTAPI APP
# =========================================================

app = FastAPI(
    title="CareBridge API",
    description="Agentic AI-Based Patient Recovery & Care Coordination System",
    version="1.0.0"
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

_extra_origins = [
    origin.strip()
    for origin in os.environ.get("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "https://carebridge-frontend.vercel.app",
        "https://carebridge-frontend-apyvzbxs7-care-bridge6.vercel.app",
        *_extra_origins,
    ],
    allow_origin_regex=r"https://carebridge-frontend.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# ROUTERS
# =========================================================

app.include_router(auth_router)
app.include_router(patient_router)
app.include_router(document_router)
app.include_router(medicine_router)
app.include_router(recovery_router)
app.include_router(followup_router)
app.include_router(coordinator_router)
app.include_router(caregiver_router)


# =========================================================
# BASIC ROUTES
# =========================================================

@app.get("/")
def home():
    return {
        "message": "CareBridge API is running successfully!"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
