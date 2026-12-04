from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
import os
import re
import fitz
import pymupdf
import pytesseract
from PIL import Image, ImageFile, UnidentifiedImageError
from io import BytesIO
from datetime import date, datetime

from auth_dependency import get_current_user
from database import get_db
from models import CaregiverPatient, FollowUp, MedicalDocument, Medicine, User
from agents.document_agent import analyze_document
from agents.report_explainer import explain_report
from ocr_utils import read_image, merge_quality, sanitize_text, assess_quality

ImageFile.LOAD_TRUNCATED_IMAGES = True

router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


UPLOAD_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
)
os.makedirs(UPLOAD_DIR, exist_ok=True)
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB

# ============================================================
# OCR HELPERS
# ============================================================

# Tesseract is installed system-wide on Windows and is available
# through PATH. If PATH is not configured, set the executable path
# below to your local tesseract.exe location.
try:
    pytesseract.get_tesseract_version()
except Exception:
    possible_tesseract_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]

    for tesseract_path in possible_tesseract_paths:
        if os.path.exists(tesseract_path):
            pytesseract.pytesseract.tesseract_cmd = tesseract_path
            break


def _ocr_language():
    """English, plus Hindi if the Tesseract Hindi pack (hin) is installed."""
    try:
        installed = pytesseract.get_languages(config="")
        return "eng+hin" if "hin" in installed else "eng"
    except Exception:
        return "eng"


OCR_LANG = _ocr_language()


def ocr_image(image):
    """
    OCR one PIL image (cleaned, confidence-filtered).
    Returns {"text": ..., "quality": {...}}.
    """
    try:
        return read_image(image, lang=OCR_LANG)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"OCR processing failed: {str(e)}"
        )


def extract_text_with_ocr_from_pdf(file_path):
    """
    Render PDF pages to images using PyMuPDF and OCR each page.
    Returns (text, quality).
    """
    pages = []
    texts = []
    pdf_document = None

    try:
        pdf_document = pymupdf.open(file_path)
        if len(pdf_document) == 0:
            raise HTTPException(status_code=400, detail="The uploaded PDF has no pages.")

        for page_number, page in enumerate(pdf_document):
            # 3x resolution (about 216 DPI) on standard pages, capped for oversized pages.
            long_pt = max(page.rect.width, page.rect.height, 1.0)
            zoom = min(3.0, max(1.0, 2600.0 / long_pt))
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            image = Image.open(BytesIO(pixmap.tobytes("png")))

            result = ocr_image(image)
            pages.append(result)

            if result["text"]:
                texts.append(f"--- Page {page_number + 1} ---\n{result['text']}")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not perform OCR on PDF: {str(e)}"
        )
    finally:
        if pdf_document is not None:
            pdf_document.close()

    return "\n\n".join(texts).strip(), merge_quality(pages)


def extract_text_from_image(file_path):
    """
    OCR a JPG/JPEG/PNG document image. Returns (text, quality).
    """
    try:
        with Image.open(file_path) as image:
            image.load()
            result = ocr_image(image)
        return result["text"], result["quality"]

    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError) as e:
        raise HTTPException(
            status_code=400,
            detail="Could not read the image file. Please upload a valid, uncorrupted PNG or JPG document."
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Could not process image for OCR: {str(e)}"
        )


# ============================================================
# HELPER
# ============================================================

def parse_followup_date(date_value):

    if not date_value:
        return None

    if isinstance(date_value, date):
        return date_value

    if isinstance(date_value, str):

        formats = [
            "%Y-%m-%d",
            "%B %d, %Y",
            "%b %d, %Y",
            "%m/%d/%Y",
            "%m-%d-%Y",
            "%d/%m/%Y",
            "%d-%m-%Y",
        ]

        for fmt in formats:

            try:
                return datetime.strptime(
                    date_value.strip(),
                    fmt
                ).date()

            except ValueError:
                continue

    return None


# ============================================================
# ANALYSIS BUILDER (shared by upload and re-analyse)
# ============================================================

def build_analysis(text, ocr_quality):
    """
    Run the analyzers and return everything the frontend needs:
    analysis, explanation, care_plan, ocr_quality.

    If OCR quality is "low" or "poor" nothing is explained yet: a medical
    explanation built from half-read text would be worse than none. The
    person corrects the text and re-analyses via /reanalyze.
    """

    empty_plan = {
        "medicines": [],
        "followups": [],
        "instructions": [],
        "symptoms": []
    }

    level = ocr_quality.get("level")

    if level in ("low", "poor"):
        # "low"  -> partly readable: ask the person to check the text first
        # "poor" -> unreadable: ask for a clearer photo or typed text
        return {
            "ocr_quality": ocr_quality,
            "analysis": {},
            "explanation": {
                "status": "unreadable" if level == "poor" else "needs_review"
            },
            "care_plan": empty_plan,
        }

    try:
        analysis = analyze_document(text)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Document AI analysis failed: {str(e)}"
        )

    information = analysis.get("information", {})

    # Plain-language explanation (English + Hindi). It also gives cleaner
    # medicines / follow-ups / instructions, used to pre-fill the care plan.
    try:
        explanation = explain_report(text)
    except Exception:
        explanation = {"status": "error"}

    structured = explanation.get("structured") or {}

    if structured.get("medicines"):
        information["medications"] = structured["medicines"]
    if structured.get("followups"):
        information["followups"] = structured["followups"]
    if structured.get("instructions"):
        information["instructions"] = structured["instructions"]

    medicines_for_review = []
    for item in information.get("medications", []):
        if isinstance(item, dict):
            name = item.get("name")
            dosage = item.get("dosage")
            schedule = item.get("schedule")
            duration = item.get("duration")
        else:
            name, dosage, schedule, duration = str(item), None, None, None

        if not name:
            continue

        medicines_for_review.append({
            "name": name,
            "dosage": dosage,
            "schedule": schedule,
            "duration": duration,
            "verified": False
        })

    followups_for_review = []
    for item in information.get("followups", []):
        if isinstance(item, dict):
            title = item.get("title")
            followup_date = parse_followup_date(item.get("date"))
        else:
            title, followup_date = str(item), None

        if not title:
            continue

        followups_for_review.append({
            "title": title,
            "date": str(followup_date) if followup_date else None,
            "verified": False
        })

    return {
        "ocr_quality": ocr_quality,
        "analysis": analysis,
        "explanation": explanation,
        "care_plan": {
            "medicines": medicines_for_review,
            "followups": followups_for_review,
            "instructions": information.get("instructions", []),
            "symptoms": information.get("symptoms", []),
        },
    }


# ============================================================
# UPLOAD + AI ANALYSIS
#
# IMPORTANT:
# This endpoint DOES NOT save AI medicines/follow-ups.
# It only saves the document and returns the extracted
# care-plan information for human verification.
# ============================================================

def _authorize_document_access(db: Session, current_user: dict, patient_id: int):
    """Ensure the authenticated user is either the patient or an approved active caregiver."""
    user_id = current_user["user_id"]
    role = current_user["role"]

    if role == "patient":
        if user_id != patient_id:
            raise HTTPException(
                status_code=403,
                detail="You are not authorized to access another patient's documents",
            )
        return

    if role == "caregiver":
        relationship = (
            db.query(CaregiverPatient)
            .filter(
                CaregiverPatient.caregiver_id == user_id,
                CaregiverPatient.patient_id == patient_id,
                CaregiverPatient.status == "active",
            )
            .first()
        )
        if not relationship:
            raise HTTPException(
                status_code=403,
                detail="Caregiver is not authorized to access this patient's documents",
            )
        return

    raise HTTPException(status_code=403, detail="Access denied")


@router.post("/upload/{user_id}")
async def upload_document(
    user_id: int,
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _authorize_document_access(db, current_user, user_id)

    # --------------------------------------------------------
    # Check patient
    # --------------------------------------------------------

    patient = db.query(User).filter(
        User.id == user_id,
        User.role == "patient"
    ).first()

    if not patient:

        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    # --------------------------------------------------------
    # Check file
    # --------------------------------------------------------

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="No file selected"
        )

    allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg"}
    file_extension = os.path.splitext(
        file.filename.lower()
    )[1]

    if file_extension not in allowed_extensions:

        raise HTTPException(
            status_code=400,
            detail="Only PDF, PNG, JPG and JPEG files are supported"
        )

    # --------------------------------------------------------
    # Create unique filename
    # --------------------------------------------------------

    safe_filename = os.path.basename(
        file.filename
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    stored_filename = (
        f"{user_id}_{timestamp}_{safe_filename}"
    )

    file_path = os.path.join(
        UPLOAD_DIR,
        stored_filename
    )

    # --------------------------------------------------------
    # Save uploaded file
    # --------------------------------------------------------

    contents = await file.read()

    if not contents:

        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(contents) > MAX_UPLOAD_BYTES:

        raise HTTPException(
            status_code=400,
            detail="File is too large. Maximum allowed size is 15 MB."
        )

    with open(file_path, "wb") as f:
        f.write(contents)

    def _cleanup_file():
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except OSError:
            pass

    # --------------------------------------------------------
    # Extract text
    #
    # 1. PDF with a real text layer -> use PDF text extraction.
    # 2. Scanned/handwritten PDF -> render pages and run OCR.
    # 3. JPG/JPEG/PNG -> run OCR directly.
    # --------------------------------------------------------

    extracted_text = ""
    extraction_method = "unknown"
    ocr_quality = assess_quality(100, 100, 100.0)  # real text layer = trusted

    try:
        if file_extension == ".pdf":
            pdf_document = None
            try:
                pdf_document = pymupdf.open(file_path)
                if len(pdf_document) == 0:
                    raise HTTPException(status_code=400, detail="The uploaded PDF contains no pages.")

                text_parts = []

                for page in pdf_document:
                    page_text = page.get_text().strip()

                    if page_text:
                        text_parts.append(page_text)

                extracted_text = "\n\n".join(
                    text_parts
                ).strip()

            except HTTPException:
                raise
            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"Could not read PDF: {str(e)}"
                )
            finally:
                if pdf_document is not None:
                    pdf_document.close()

            # Check if extracted PDF text is real readable text (not empty or broken cid glyphs)
            usable_text = re.sub(r"\(cid:\d+\)|\ufffd", "", extracted_text).strip()
            if len(usable_text) >= 30:
                extracted_text = usable_text
                extraction_method = "pdf_text"

            else:
                extracted_text, ocr_quality = extract_text_with_ocr_from_pdf(
                    file_path
                )
                extraction_method = "ocr"

        else:
            extracted_text, ocr_quality = extract_text_from_image(
                file_path
            )
            extraction_method = "ocr"

        # --------------------------------------------------------
        # Final OCR/text validation
        # --------------------------------------------------------

        if not extracted_text.strip():

            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text could be extracted from the uploaded document. "
                    "The file may be blank, blurry, or unreadable. Please upload a clearer document."
                )
            )
    except Exception:
        _cleanup_file()
        raise

    # --------------------------------------------------------
    # Analyse (skipped when the OCR result is too poor to trust)
    # --------------------------------------------------------

    payload = build_analysis(extracted_text, ocr_quality)

    # --------------------------------------------------------
    # SAVE ONLY DOCUMENT
    #
    # Do NOT create Medicine / FollowUp records here.
    # --------------------------------------------------------

    document = MedicalDocument(
        user_id=user_id,
        filename=safe_filename,
        extracted_text=extracted_text
    )

    db.add(document)

    db.commit()

    db.refresh(document)

    return {

        "message":
            "Document uploaded and AI analysis completed. "
            "Please review and confirm the extracted care plan.",

        "document_id":
            document.id,

        "filename":
            document.filename,

        "extracted_text":
            extracted_text,

        "extraction_method":
            extraction_method,

        **payload,

        "requires_confirmation":
            True
    }


# ============================================================
# RE-ANALYSE AFTER THE USER CORRECTS THE TEXT
# ============================================================

@router.post("/reanalyze/{document_id}")
def reanalyze_document(
    document_id: int,
    body: dict,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):

    document = db.query(MedicalDocument).filter(
        MedicalDocument.id == document_id
    ).first()

    if not document:
        raise HTTPException(status_code=404, detail="Medical document not found")

    _authorize_document_access(db, current_user, document.user_id)

    text = (body.get("text") or "").strip()

    if len(text) < 20:
        raise HTTPException(
            status_code=422,
            detail="Please type or paste the report text first."
        )

    document.extracted_text = text
    db.commit()

    # The person has checked this text, so it is trusted.
    payload = build_analysis(text, assess_quality(100, 100, 100.0))

    return {
        "document_id": document.id,
        "filename": document.filename,
        "extracted_text": text,
        "extraction_method": "edited",
        **payload,
        "requires_confirmation": True
    }


# ============================================================
# CONFIRM CARE PLAN
#
# This is the important new endpoint.
#
# AI extracted data is saved to the real database ONLY after
# patient/caregiver confirms it.
# ============================================================

@router.post("/confirm/{document_id}")
def confirm_care_plan(
    document_id: int,
    care_plan: dict,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # --------------------------------------------------------
    # Find document
    # --------------------------------------------------------

    document = db.query(
        MedicalDocument
    ).filter(
        MedicalDocument.id == document_id
    ).first()

    if not document:

        raise HTTPException(
            status_code=404,
            detail="Medical document not found"
        )

    _authorize_document_access(db, current_user, document.user_id)

    user_id = document.user_id

    # ========================================================
    # MEDICINES
    # ========================================================

    medicines = care_plan.get(
        "medicines",
        []
    )

    medicines_saved = []

    for medicine_data in medicines:

        if not isinstance(
            medicine_data,
            dict
        ):
            continue

        name = (medicine_data.get("name") or "").strip()

        dosage = (medicine_data.get("dosage") or "").strip() or None

        schedule = (medicine_data.get("schedule") or "").strip() or None

        if not name:

            continue

        # ----------------------------------------------------
        # Prevent duplicates
        # ----------------------------------------------------

        existing = db.query(
            Medicine
        ).filter(
            Medicine.user_id == user_id,
            Medicine.name == name,
            Medicine.dosage == dosage
        ).first()

        if existing:

            # Update schedule if user confirmed
            if schedule:

                existing.schedule = schedule

            medicines_saved.append({

                "id":
                    existing.id,

                "name":
                    existing.name,

                "dosage":
                    existing.dosage,

                "schedule":
                    existing.schedule,

                "existing":
                    True
            })

            continue

        # ----------------------------------------------------
        # Create medicine
        # ----------------------------------------------------

        new_medicine = Medicine(

            user_id=user_id,

            name=name,

            dosage=dosage,

            schedule=schedule,

            taken=False
        )

        db.add(
            new_medicine
        )

        db.flush()

        medicines_saved.append({

            "id":
                new_medicine.id,

            "name":
                new_medicine.name,

            "dosage":
                new_medicine.dosage,

            "schedule":
                new_medicine.schedule,

            "existing":
                False
        })

    # ========================================================
    # FOLLOW-UPS
    # ========================================================

    followups = care_plan.get(
        "followups",
        []
    )

    followups_saved = []

    for followup_data in followups:

        if not isinstance(
            followup_data,
            dict
        ):
            continue

        title = followup_data.get(
            "title"
        )

        date_value = followup_data.get(
            "date"
        )

        if not title:

            continue

        followup_date = parse_followup_date(
            date_value
        )

        # ----------------------------------------------------
        # Prevent duplicate follow-ups
        # ----------------------------------------------------

        existing = db.query(
            FollowUp
        ).filter(
            FollowUp.user_id == user_id,
            FollowUp.title == title,
            FollowUp.date == followup_date
        ).first()

        if existing:

            followups_saved.append({

                "id":
                    existing.id,

                "title":
                    existing.title,

                "date":
                    str(existing.date)
                    if existing.date
                    else None,

                "existing":
                    True
            })

            continue

        # ----------------------------------------------------
        # Create follow-up
        # ----------------------------------------------------

        new_followup = FollowUp(

            user_id=user_id,

            title=title,

            date=followup_date,

            completed=False
        )

        db.add(
            new_followup
        )

        db.flush()

        followups_saved.append({

            "id":
                new_followup.id,

            "title":
                new_followup.title,

            "date":
                str(new_followup.date)
                if new_followup.date
                else None,

            "existing":
                False
        })

    # --------------------------------------------------------
    # Commit verified care plan
    # --------------------------------------------------------

    db.commit()

    return {

        "message":
            "Care plan confirmed and saved successfully",

        "document_id":
            document.id,

        "patient_id":
            user_id,

        "medicines_saved":
            medicines_saved,

        "followups_saved":
            followups_saved,

        "status":
            "confirmed"
    }


# ============================================================
# EXPLAIN AN ALREADY-UPLOADED DOCUMENT
#
# Lets the patient re-open the simple English / Hindi
# explanation of any earlier report.
# ============================================================

@router.get("/explain/{document_id}")
def explain_uploaded_document(
    document_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):

    document = db.query(
        MedicalDocument
    ).filter(
        MedicalDocument.id == document_id
    ).first()

    if not document:

        raise HTTPException(
            status_code=404,
            detail="Medical document not found"
        )

    _authorize_document_access(db, current_user, document.user_id)

    # Older uploads may contain OCR junk: clean it before explaining.
    text, quality = sanitize_text(document.extracted_text or "")

    if quality["level"] == "poor":
        explanation = {"status": "unreadable"}
    elif quality["level"] == "low":
        explanation = {"status": "needs_review"}
    else:
        explanation = explain_report(text)

    return {

        "document_id":
            document.id,

        "filename":
            document.filename,

        "extracted_text":
            document.extracted_text or "",

        "ocr_quality":
            quality,

        "explanation":
            explanation
    }


# ============================================================
# GET DOCUMENTS
# ============================================================

@router.get("/{user_id}")
def get_documents(
    user_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _authorize_document_access(db, current_user, user_id)

    patient = db.query(User).filter(
        User.id == user_id,
        User.role == "patient"
    ).first()

    if not patient:

        raise HTTPException(
            status_code=404,
            detail="Patient not found"
        )

    documents = db.query(
        MedicalDocument
    ).filter(
        MedicalDocument.user_id == user_id
    ).order_by(
        MedicalDocument.id.desc()
    ).all()

    return {

        "patient_id":
            user_id,

        "total_documents":
            len(documents),

        "documents":
            documents
    }