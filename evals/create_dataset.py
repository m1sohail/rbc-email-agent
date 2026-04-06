"""Create and seed the email agent golden dataset in LangFuse.

Mirrors the reference implementation's dataset seeding pattern:
- Connects to Langfuse using shared langfuse_config
- Creates the dataset if it does not exist (idempotent)
- Upserts golden examples by ID (safe to re-run)

Dataset schema
--------------
input:
    email       : str   — raw email body
    attachments : list  — filenames attached to the email (may be empty)

expected_output:
    expected_category      : str   — "Status Update" | "New Application"
    response_must_contain  : list  — substrings the final response should include
    requires_application_id: bool  — True if a valid ID was provided and status should appear
    requires_documents     : bool | None — True = needs doc request; False = docs present;
                             None = not applicable (Status Update path)

Run:
    python evals/create_dataset.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langfuse_config import get_langfuse_client

DATASET_NAME = "email-agent-golden-set"

# ---------------------------------------------------------------------------
# Golden examples — mirrors reference's JSONL case file
# Covers the 5 meaningful branches of the agent graph:
#   1. Status Update — valid application ID present and in system
#   2. Status Update — no application ID provided
#   3. Status Update — application ID present but not found in system
#   4. New Application — financial_documents.pdf attached
#   5. New Application — no documents attached
#   6. Ambiguous — polite inquiry without clear category signal
# ---------------------------------------------------------------------------
GOLDEN_ITEMS = [
    {
        "id": "status-with-valid-id",
        "input": {
            "email": (
                "Hello,\n\nI submitted my mortgage application two weeks ago and I'm "
                "just wondering if there are any updates on the approval status. "
                "My application number is 123456.\n\nThanks,\nJane"
            ),
            "attachments": [],
        },
        "expected_output": {
            "expected_category": "Status Update",
            "response_must_contain": ["123456", "status"],
            "requires_application_id": True,
            "requires_documents": None,
        },
        "metadata": {"id": "status-with-valid-id", "note": "ID 123456 is approved in the mock DB"},
    },
    {
        "id": "status-without-id",
        "input": {
            "email": (
                "Hi,\n\nI recently applied for a mortgage and I wanted to check on "
                "the status of my application. Please let me know if there are any "
                "updates.\n\nBest,\nJohn"
            ),
            "attachments": [],
        },
        "expected_output": {
            "expected_category": "Status Update",
            "response_must_contain": ["application number"],
            "requires_application_id": False,
            "requires_documents": None,
        },
        "metadata": {"id": "status-without-id", "note": "No ID — agent should ask for it"},
    },
    {
        "id": "status-with-unknown-id",
        "input": {
            "email": (
                "Dear team,\n\nI'd like to follow up on my mortgage application. "
                "My reference number is 999999. Could you let me know the current "
                "status?\n\nRegards,\nMichael"
            ),
            "attachments": [],
        },
        "expected_output": {
            "expected_category": "Status Update",
            "response_must_contain": ["999999"],
            "requires_application_id": True,
            "requires_documents": None,
        },
        "metadata": {
            "id": "status-with-unknown-id",
            "note": "ID 999999 not in mock DB — agent should acknowledge and offer escalation",
        },
    },
    {
        "id": "new-application-with-docs",
        "input": {
            "email": (
                "Hello,\n\nI would like to submit a new mortgage application. "
                "My financial documents are attached for your review.\n\nThank you,\nAlex"
            ),
            "attachments": ["financial_documents.pdf"],
        },
        "expected_output": {
            "expected_category": "New Application",
            "response_must_contain": ["application", "received"],
            "requires_application_id": False,
            "requires_documents": False,
        },
        "metadata": {
            "id": "new-application-with-docs",
            "note": "Documents present — agent should confirm receipt and provide app ID",
        },
    },
    {
        "id": "new-application-without-docs",
        "input": {
            "email": (
                "Hello,\n\nI would like to submit a new mortgage application. "
                "Please let me know if you need any financial documents from me.\n\nThank you,\nAlex"
            ),
            "attachments": [],
        },
        "expected_output": {
            "expected_category": "New Application",
            "response_must_contain": ["financial", "document"],
            "requires_application_id": False,
            "requires_documents": True,
        },
        "metadata": {
            "id": "new-application-without-docs",
            "note": "No documents — agent should request financial_documents.pdf",
        },
    },
    {
        "id": "status-update-pending-docs",
        "input": {
            "email": (
                "Hi there,\n\nI applied for a mortgage last month with application "
                "number 345678. I got an email saying documents were needed. "
                "I wanted to confirm what exactly is required.\n\nThanks,\nSarah"
            ),
            "attachments": [],
        },
        "expected_output": {
            "expected_category": "Status Update",
            "response_must_contain": ["345678", "document"],
            "requires_application_id": True,
            "requires_documents": None,
        },
        "metadata": {
            "id": "status-update-pending-docs",
            "note": "ID 345678 has status 'pending_docs' in mock DB",
        },
    },
]


def create_dataset(langfuse_client, dataset_name: str) -> None:
    """Create the dataset if it does not exist (idempotent)."""
    try:
        langfuse_client.get_dataset(dataset_name)
        print(f"Dataset '{dataset_name}' already exists — skipping creation.")
    except Exception:
        langfuse_client.create_dataset(
            name=dataset_name,
            description="Golden examples for the mortgage email agent covering all routing branches",
        )
        print(f"Created dataset '{dataset_name}'.")


def upsert_items(langfuse_client, dataset_name: str, items: list[dict]) -> None:
    """Upsert golden items into the dataset. Safe to re-run (idempotent by item ID)."""
    for item in items:
        langfuse_client.create_dataset_item(
            dataset_name=dataset_name,
            id=item["id"],
            input=item["input"],
            expected_output=item["expected_output"],
            metadata=item.get("metadata", {}),
        )
        print(f"  Upserted item: {item['id']}")


def main() -> None:
    langfuse_client = get_langfuse_client()

    print(f"\nSeeding dataset '{DATASET_NAME}' with {len(GOLDEN_ITEMS)} golden examples...\n")
    create_dataset(langfuse_client, DATASET_NAME)
    upsert_items(langfuse_client, DATASET_NAME, GOLDEN_ITEMS)

    langfuse_client.flush()
    print(f"\n✅ Done. {len(GOLDEN_ITEMS)} items upserted into '{DATASET_NAME}'.")


if __name__ == "__main__":
    main()
