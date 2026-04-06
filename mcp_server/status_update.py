import os
import json
from agents.state import EmailState

def status_update(state: EmailState) -> dict:
    """Return the status string for an application referenced in the email.

    Leverage the application_id is found in data/application_status.json the matching
    status is returned as {"application_status": status}; otherwise an
    empty dict is returned.
    """

    app_id = state.get("application_id")
    if not app_id:
        return {}

    data_path = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "data", "application_status.json")
    )

    try:
        with open(data_path, "r") as f:
            records = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    for rec in records:
        if rec.get("application_id") == app_id:
            return {"application_status": rec.get("status")}
    return {}

