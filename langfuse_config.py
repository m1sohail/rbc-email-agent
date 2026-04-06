"""LangFuse v4 initialization for the email agent.

Mirrors the reference implementation's initialization pattern:
- Singleton Langfuse client (equivalent to reference's AsyncClientManager)
- CallbackHandler factory for LangChain/LangGraph auto-instrumentation
  (equivalent to OTEL + GoogleADKInstrumentor in the reference)

In Langfuse v4 the SDK is OTEL-native. CallbackHandler only accepts public_key
and trace_context; session/user metadata is set via start_as_current_observation().

Required env vars (same as reference):
    LANGFUSE_PUBLIC_KEY
    LANGFUSE_SECRET_KEY
    LANGFUSE_HOST       (optional, defaults to https://cloud.langfuse.com)

Run this file directly to verify credentials:
    python langfuse_config.py
"""

import os

from dotenv import load_dotenv
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

load_dotenv()

_langfuse_client: Langfuse | None = None


def get_langfuse_client() -> Langfuse:
    """Return the singleton Langfuse client, initializing it on first call."""
    global _langfuse_client
    if _langfuse_client is None:
        _langfuse_client = Langfuse(
            public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
            secret_key=os.environ["LANGFUSE_SECRET_KEY"],
            host=os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com"),
        )
    return _langfuse_client


def get_callback_handler(trace_context: dict | None = None) -> CallbackHandler:
    """Return a LangFuse v4 CallbackHandler for LangGraph/LangChain auto-instrumentation.

    Pass the returned handler into graph.ainvoke() via:
        config={"callbacks": [handler]}

    This is the email agent's equivalent of init_tracing() + GoogleADKInstrumentor()
    in the reference: all LangGraph nodes and LLM calls are automatically captured
    as nested OTEL spans under one trace per email processed.

    In Langfuse v4, session_id/user_id/tags are set by wrapping the call with
    langfuse.start_as_current_observation() — see agent_flow.py:main() for usage.

    Parameters
    ----------
    trace_context : dict, optional
        Optional OTEL trace context dict, e.g. {"trace_id": "..."} to attach
        LangGraph spans to an existing upstream trace.
    """
    return CallbackHandler(
        public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
        trace_context=trace_context,
    )


def auth_check() -> bool:
    """Verify Langfuse credentials. Mirrors reference's auth_check() in init_tracing()."""
    client = get_langfuse_client()
    try:
        result = client.auth_check()
        if result:
            print("[OK] LangFuse auth check passed.")
        else:
            print("[FAIL] LangFuse auth check failed.")
        return result
    except Exception as exc:
        print(f"[ERROR] LangFuse auth check error: {exc}")
        return False


if __name__ == "__main__":
    auth_check()
