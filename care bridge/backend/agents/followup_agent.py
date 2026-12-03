def analyze_followups(followups):
    """
    Analyze patient's follow-up tasks.
    """

    if not followups:
        return {
            "status": "no_data",
            "message": "No follow-up appointments found.",
            "total_followups": 0,
            "completed": 0,
            "pending": 0
        }

    total = len(followups)

    completed = sum(
        1
        for followup in followups
        if followup.completed
    )

    pending = total - completed

    if pending == 0:
        status = "complete"
        message = "All follow-up tasks are completed."

    elif completed == 0:
        status = "attention"
        message = "You have pending follow-up tasks."

    else:
        status = "pending"
        message = "Some follow-up tasks are still pending."

    return {
        "status": status,
        "total_followups": total,
        "completed": completed,
        "pending": pending,
        "message": message
    }