def analyze_recovery(checkins):
    """
    Analyze patient's recovery check-ins.
    """

    if not checkins:
        return {
            "status": "no_data",
            "message": "No recovery data available."
        }

    # DB query usually ASC order mein aa rahi hai,
    # but this also works safely if order changes.
    data = sorted(
        checkins,
        key=lambda x: x.date
    )

    latest = data[-1]

    if len(data) == 1:
        return {
            "status": "monitoring",
            "message": "Recovery monitoring started.",
            "latest_pain": latest.pain,
            "latest_energy": latest.energy,
            "latest_temperature": latest.temperature
        }

    previous = data[-2]

    pain_change = (latest.pain or 0) - (previous.pain or 0)
    energy_change = (latest.energy or 0) - (previous.energy or 0)

    if pain_change <= -2 or energy_change >= 2:
        return {
            "status": "improving",
            "message": "Recovery indicators are showing improvement.",
            "pain_change": pain_change,
            "energy_change": energy_change
        }

    if pain_change >= 2 or energy_change <= -2:
        return {
            "status": "attention",
            "message": "Recovery data shows a change that needs attention.",
            "pain_change": pain_change,
            "energy_change": energy_change
        }

    return {
        "status": "stable",
        "message": "Recovery trend appears stable.",
        "pain_change": pain_change,
        "energy_change": energy_change
    }