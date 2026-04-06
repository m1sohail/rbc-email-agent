import re

def extract_application_id_from_email(email_text: str) -> dict:
    import re
    """
    Extract application IDs from email text.

    Returns:
        {"application_id": id} if one found
        {"application_id": "MULTIPLE"} if multiple found
        {"application_id": None} if none found
    """
    patterns = [
        r"\b(?:application|app)\b\s*(?:number|id|no|ref|reference)?\s*(?:is|:|=)?\s*\b([A-Za-z0-9-]{4,})\b",
        r"\b(?:application|app)\b\s*(?:number|id|no|ref|reference)?\s*\[([A-Za-z0-9-]{4,})\]",
    ]

    ids = []

    for pattern in patterns:
        matches = re.findall(pattern, email_text, re.IGNORECASE)
        for match in matches:
            for part in re.split(r"\s*(?:and|or|,)\s*", match):
                cleaned = part.strip()
                if cleaned and re.fullmatch(r"[A-Za-z0-9-]{4,}", cleaned):
                    ids.append(cleaned)

    unique_ids = list(set(ids))

    if not unique_ids:
        return {"application_id": None}
    elif len(unique_ids) == 1:
        return {"application_id": unique_ids[0]}
    else:
        return {"application_id": "MULTIPLE"}