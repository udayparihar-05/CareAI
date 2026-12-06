def build_symptom_guidance(
    selected,
    symptom_labels,
    duration,
    duration_labels,
    severity,
    age_range,
    age_labels,
):
    """Build non-diagnostic educational guidance for the symptom checker."""

    selected_labels = [
        symptom_labels.get(item, item.replace("_", " ").title())
        for item in selected
    ]

    duration_label = duration_labels.get(duration, "Not specified")
    age_label = age_labels.get(age_range, "Not specified")

    symptom_lines = "\n".join(
        f"- {label}" for label in selected_labels
    )

    severity_note = (
        "This is a self-reported number, not a clinical risk score."
    )

    if severity >= 8:
        attention_note = (
            "You reported a high symptom severity. Please seek prompt "
            "assessment from a qualified healthcare professional."
        )
    elif severity >= 5:
        attention_note = (
            "You reported moderate symptom severity. Consider discussing "
            "your symptoms with a qualified healthcare professional, "
            "especially if they persist or worsen."
        )
    else:
        attention_note = (
            "Continue to monitor how you feel. Contact a qualified "
            "healthcare professional if symptoms persist, worsen, "
            "or concern you."
        )

    duration_note = (
        "You reported ongoing or recurring symptoms. Consider discussing "
        "the pattern with a qualified healthcare professional."
        if duration in {"over_1_week", "ongoing"}
        else
        "The duration is recorded for your reference. This tool cannot "
        "determine what is causing the symptoms."
    )

    return (
        "Educational information only: CareAI cannot diagnose conditions, "
        "identify the cause of symptoms, or recommend treatment.\n\n"
        f"Symptoms you selected:\n{symptom_lines}\n\n"
        f"Duration reported: {duration_label}\n"
        f"Severity reported: {severity}/10\n"
        f"Age group: {age_label}\n\n"
        f"Severity note: {severity_note}\n\n"
        f"{attention_note}\n\n"
        f"{duration_note}\n\n"
        "General safety guidance: If symptoms are severe, worsening, "
        "persistent, or concerning, contact a qualified healthcare "
        "professional. If an emergency warning sign occurs, seek "
        "emergency help immediately."
    )
