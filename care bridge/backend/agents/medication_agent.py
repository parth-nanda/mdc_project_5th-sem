def analyze_medications(medicines):
    """
    Analyze patient's medication adherence.
    """

    if not medicines:
        return {
            "status": "no_data",
            "message": "No medicines found.",
            "total_medicines": 0,
            "taken_medicines": 0,
            "adherence_percentage": 0
        }

    total = len(medicines)

    taken = sum(
        1
        for medicine in medicines
        if medicine.taken
    )

    adherence = (taken / total) * 100

    if adherence == 100:
        status = "good"
        message = "All prescribed medicines are marked as taken."

    elif adherence >= 75:
        status = "moderate"
        message = "Most medicines are being taken as scheduled."

    else:
        status = "attention"
        message = (
            "Some medicines are not marked as taken. "
            "Please follow the prescribed medication schedule."
        )

    return {
        "status": status,
        "total_medicines": total,
        "taken_medicines": taken,
        "adherence_percentage": round(adherence, 2),
        "message": message
    }