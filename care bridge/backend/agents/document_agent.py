import re
from datetime import datetime


def parse_date(date_text):
    """
    Convert different date formats into YYYY-MM-DD.
    """

    if not date_text:
        return None

    date_text = date_text.strip()

    formats = [
        "%B %d, %Y",   # January 19, 2023
        "%b %d, %Y",   # Jan 19, 2023
        "%m/%d/%Y",    # 01/19/2023
        "%m-%d-%Y",    # 01-19-2023
    ]

    for fmt in formats:

        try:

            parsed = datetime.strptime(
                date_text,
                fmt
            )

            return parsed.strftime(
                "%Y-%m-%d"
            )

        except ValueError:
            continue

    return None


def analyze_document(text):

    if not text or not text.strip():

        return {
            "status": "no_data",
            "message": "No document text available."
        }

    # =====================================================
    # CLEAN PDF TEXT
    # =====================================================

    text = text.replace("\n", " ")

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    text_lower = text.lower()

    medications = []
    symptoms = []
    followups = []
    instructions = []

    # =====================================================
    # MEDICATIONS
    # =====================================================

    medication_pattern = (
        r"\b([A-Za-z][A-Za-z0-9-]*)\s+"
        r"(\d+(?:\.\d+)?)\s*"
        r"(mg|mcg|g|ml)\b"
    )

    matches = re.findall(
        medication_pattern,
        text,
        re.IGNORECASE
    )

    for name, dosage, unit in matches:

        medication = {
            "name": name,
            "dosage": f"{dosage} {unit}"
        }

        if medication not in medications:

            medications.append(
                medication
            )

    # =====================================================
    # SYMPTOMS
    # =====================================================

    symptom_words = [

        "pain",
        "fever",
        "cough",
        "headache",
        "nausea",
        "vomiting",
        "fatigue",
        "weakness",
        "swelling",
        "dizziness",
        "breathing difficulty",
        "shortness of breath"

    ]

    for symptom in symptom_words:

        if symptom in text_lower:

            symptoms.append(
                symptom
            )

    # =====================================================
    # FOLLOW-UP DETECTION
    # =====================================================

    followup_patterns = [

        r"follow[- ]?up\s+appointment[^.]*",

        r"follow[- ]?up[^.]*",

        r"appointment[^.]*"

    ]

    for pattern in followup_patterns:

        matches = re.findall(
            pattern,
            text,
            re.IGNORECASE
        )

        for match in matches:

            clean_match = match.strip()

            if (
                clean_match
                and clean_match not in followups
            ):

                followups.append(
                    clean_match
                )

    # =====================================================
    # REMOVE DUPLICATE FOLLOW-UPS
    # =====================================================

    unique_followups = []

    for item in followups:

        item_clean = (
            item
            .lower()
            .strip()
        )

        already_exists = False

        for existing in unique_followups:

            existing_clean = (
                existing
                .lower()
                .strip()
            )

            if (
                item_clean in existing_clean
                or existing_clean in item_clean
            ):

                already_exists = True

                break

        if not already_exists:

            unique_followups.append(
                item
            )

    followups = unique_followups

    # =====================================================
    # IMPORTANT:
    # FIND APPOINTMENT DATE FROM ENTIRE DOCUMENT
    # =====================================================

    appointment_date = None

    # -----------------------------------------------------
    # Pattern 1
    # Appointment scheduled January 19, 2023
    # Appointment is scheduled January 19, 2023
    # -----------------------------------------------------

    appointment_date_patterns = [

        r"(?:appointment|follow[- ]?up)"
        r"[^.]{0,150}?"
        r"\b("
        r"January|February|March|April|May|June|July|August|"
        r"September|October|November|December"
        r")\s+"
        r"(\d{1,2}),\s*"
        r"(\d{4})\b",

        r"(?:appointment|follow[- ]?up)"
        r"[^.]{0,150}?"
        r"\b("
        r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
        r")\.?\s+"
        r"(\d{1,2}),\s*"
        r"(\d{4})\b",

        r"(?:appointment|follow[- ]?up)"
        r"[^.]{0,150}?"
        r"\b"
        r"(\d{1,2})[/-]"
        r"(\d{1,2})[/-]"
        r"(\d{4})\b"

    ]

    for pattern in appointment_date_patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if not match:
            continue

        try:

            first = match.group(1)
            second = match.group(2)
            third = match.group(3)

            # -------------------------------------------------
            # Month name
            # -------------------------------------------------

            if first.isalpha():

                date_string = (
                    f"{first} "
                    f"{second}, "
                    f"{third}"
                )

                appointment_date = parse_date(
                    date_string
                )

            # -------------------------------------------------
            # Numeric date
            # -------------------------------------------------

            else:

                month = int(first)

                day = int(second)

                year = int(third)

                parsed = datetime(
                    year,
                    month,
                    day
                )

                appointment_date = (
                    parsed.strftime(
                        "%Y-%m-%d"
                    )
                )

        except (ValueError, TypeError):

            appointment_date = None

        if appointment_date:

            break

    # =====================================================
    # EXTRA FALLBACK:
    # FIND ANY DATE NEAR "APPOINTMENT"
    # =====================================================

    if appointment_date is None:

        generic_date_patterns = [

            r"appointment.{0,200}?"
            r"("
            r"January|February|March|April|May|June|July|August|"
            r"September|October|November|December"
            r")\s+"
            r"(\d{1,2}),\s*(\d{4})",

            r"follow[- ]?up.{0,200}?"
            r"("
            r"January|February|March|April|May|June|July|August|"
            r"September|October|November|December"
            r")\s+"
            r"(\d{1,2}),\s*(\d{4})"

        ]

        for pattern in generic_date_patterns:

            match = re.search(
                pattern,
                text,
                re.IGNORECASE
            )

            if match:

                try:

                    month = match.group(1)

                    day = match.group(2)

                    year = match.group(3)

                    appointment_date = parse_date(
                        f"{month} {day}, {year}"
                    )

                except (
                    ValueError,
                    TypeError
                ):

                    appointment_date = None

            if appointment_date:

                break

    # =====================================================
    # CREATE FOLLOW-UP RESULTS
    # =====================================================

    followup_results = []

    for followup in followups:

        extracted_date = None

        # -------------------------------------------------
        # First try date inside follow-up text
        # -------------------------------------------------

        date_patterns = [

            r"\b("
            r"January|February|March|April|May|June|July|August|"
            r"September|October|November|December"
            r")\s+"
            r"(\d{1,2}),\s*(\d{4})\b",

            r"\b("
            r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
            r")\.?\s+"
            r"(\d{1,2}),\s*(\d{4})\b",

            r"\b"
            r"(\d{1,2})[/-]"
            r"(\d{1,2})[/-]"
            r"(\d{4})\b"

        ]

        for pattern in date_patterns:

            date_match = re.search(
                pattern,
                followup,
                re.IGNORECASE
            )

            if not date_match:
                continue

            try:

                first = date_match.group(1)

                second = date_match.group(2)

                third = date_match.group(3)

                if first.isalpha():

                    extracted_date = parse_date(
                        f"{first} {second}, {third}"
                    )

                else:

                    parsed = datetime(
                        int(third),
                        int(first),
                        int(second)
                    )

                    extracted_date = (
                        parsed.strftime(
                            "%Y-%m-%d"
                        )
                    )

            except (
                ValueError,
                TypeError
            ):

                extracted_date = None

            if extracted_date:

                break

        # -------------------------------------------------
        # If no date inside follow-up,
        # use appointment date detected from document
        # -------------------------------------------------

        if extracted_date is None:

            extracted_date = appointment_date

        # -------------------------------------------------
        # SAVE
        # -------------------------------------------------

        followup_results.append({

            "title": followup,

            "date": extracted_date

        })

    # =====================================================
    # INSTRUCTIONS
    # =====================================================

    instruction_patterns = [

        r"take [^.]*",

        r"rest [^.]*",

        r"drink [^.]*",

        r"avoid [^.]*",

        r"continue [^.]*",

        r"stop [^.]*",

        r"monitor [^.]*",

        r"exercise [^.]*",

        r"diet [^.]*"

    ]

    for pattern in instruction_patterns:

        matches = re.findall(
            pattern,
            text,
            re.IGNORECASE
        )

        for match in matches:

            clean_match = match.strip()

            if (
                clean_match
                and clean_match not in instructions
            ):

                instructions.append(
                    clean_match
                )

    # =====================================================
    # DOCUMENT TYPE
    # =====================================================

    if "discharge" in text_lower:

        document_type = (
            "discharge_summary"
        )

    elif "prescription" in text_lower:

        document_type = (
            "prescription"
        )

    elif (
        "lab report" in text_lower
        or "laboratory" in text_lower
    ):

        document_type = (
            "lab_report"
        )

    elif "diagnosis" in text_lower:

        document_type = (
            "clinical_report"
        )

    else:

        document_type = (
            "medical_document"
        )

    # =====================================================
    # FINAL RESULT
    # =====================================================

    return {

        "status": "analyzed",

        "message":
            "Medical document analyzed successfully.",

        "document_type":
            document_type,

        "information": {

            "medications":
                medications,

            "symptoms":
                symptoms,

            "followups":
                followup_results,

            "instructions":
                instructions

        },

        "text_length":
            len(text)

    }