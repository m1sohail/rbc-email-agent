from agents.state import EmailState

def route(state: EmailState) -> dict:
    category = state.get("category")
    if category == "Status Update":
        state["next_node"] = "status_update"
    elif category == "New Application":
        state["next_node"] = "new_application"
    else:
        state["next_node"] = "default_node"
    return state