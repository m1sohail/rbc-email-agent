"""Unit tests for the email agent.

Coverage:
  - agents/route.py              — pure routing logic
  - agents/validate_documents.py — attachment check
  - mcp_server/identifier_check.py — regex ID extractor
  - mcp_server/status_update.py  — JSON status lookup
  - evals/evaluators.py          — deterministic graders (no LLM)
  - LangGraph graph              — structure + mocked LLM end-to-end

Tests that require a live LLM or MCP server are skipped automatically when
GOOGLE_API_KEY / MCP_SERVER_URL are not set.
"""

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Ensure project root is on the path when running from any directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# agents/route.py
# ---------------------------------------------------------------------------

class TestRoute:
    def test_status_update_sets_next_node(self):
        from agents.route import route
        state = {"category": "Status Update", "email": "...", "attachments": []}
        result = route(state)
        assert result["next_node"] == "status_update"

    def test_new_application_sets_next_node(self):
        from agents.route import route
        state = {"category": "New Application", "email": "...", "attachments": []}
        result = route(state)
        assert result["next_node"] == "new_application"

    def test_unknown_category_sets_default_node(self):
        from agents.route import route
        state = {"category": "Gibberish", "email": "...", "attachments": []}
        result = route(state)
        assert result["next_node"] == "default_node"


# ---------------------------------------------------------------------------
# agents/validate_documents.py
# ---------------------------------------------------------------------------

class TestValidateDocuments:
    def test_returns_true_when_pdf_present(self):
        from agents.validate_documents import validate_documents
        state = {"email": "...", "attachments": ["financial_documents.pdf"]}
        assert validate_documents(state) == {"documents_validated": True}

    def test_returns_false_when_no_attachments(self):
        from agents.validate_documents import validate_documents
        state = {"email": "...", "attachments": []}
        assert validate_documents(state) == {"documents_validated": False}

    def test_returns_false_when_wrong_filename(self):
        from agents.validate_documents import validate_documents
        state = {"email": "...", "attachments": ["tax_return.pdf", "bank_statement.xlsx"]}
        assert validate_documents(state) == {"documents_validated": False}

    def test_handles_missing_attachments_key(self):
        from agents.validate_documents import validate_documents
        state = {"email": "..."}
        assert validate_documents(state) == {"documents_validated": False}


# ---------------------------------------------------------------------------
# mcp_server/identifier_check.py  (pure regex — no MCP server needed)
# ---------------------------------------------------------------------------

class TestIdentifierCheck:
    def _extract(self, text):
        from mcp_server.identifier_check import extract_application_id_from_email
        return extract_application_id_from_email(text)

    def test_extracts_numeric_id_from_natural_sentence(self):
        result = self._extract(
            "My application number is 123456. Please check the status."
        )
        assert result == {"application_id": "123456"}

    def test_extracts_id_with_colon_format(self):
        result = self._extract("Application ID: 789012")
        assert result == {"application_id": "789012"}

    def test_returns_none_when_no_id_present(self):
        result = self._extract(
            "Hi, I'd like to apply for a mortgage. Please let me know next steps."
        )
        assert result == {"application_id": None}

    def test_returns_multiple_when_two_ids_found(self):
        result = self._extract(
            "My application number is 123456 and my co-applicant's app number is 234567."
        )
        assert result == {"application_id": "MULTIPLE"}


# ---------------------------------------------------------------------------
# mcp_server/status_update.py  (reads local JSON — no MCP server needed)
# ---------------------------------------------------------------------------

class TestStatusUpdate:
    def _lookup(self, application_id):
        from mcp_server.status_update import status_update
        return status_update({"application_id": application_id})

    def test_known_id_returns_status(self):
        result = self._lookup("123456")
        assert result == {"application_status": "approved"}

    def test_unknown_id_returns_empty(self):
        result = self._lookup("999999")
        assert result == {}

    def test_missing_id_returns_empty(self):
        from mcp_server.status_update import status_update
        assert status_update({}) == {}
        assert status_update({"application_id": None}) == {}


# ---------------------------------------------------------------------------
# evals/evaluators.py — category_accuracy_grader (no LLM)
# ---------------------------------------------------------------------------

class TestCategoryAccuracyGrader:
    def _grade(self, predicted, expected, response="", required=None):
        from evals.evaluators import category_accuracy_grader
        from langfuse.experiment import Evaluation
        results = category_accuracy_grader(
            input={"email": "test email", "attachments": []},
            output={"category": predicted, "draft_response": response},
            expected_output={
                "expected_category": expected,
                "response_must_contain": required or [],
            },
            metadata={},
        )
        assert all(isinstance(r, Evaluation) for r in results)
        return {r.name: r.value for r in results}

    def test_correct_category_scores_one(self):
        scores = self._grade("Status Update", "Status Update")
        assert scores["category_accuracy"] == 1.0

    def test_wrong_category_scores_zero(self):
        scores = self._grade("New Application", "Status Update")
        assert scores["category_accuracy"] == 0.0

    def test_response_coverage_full_match(self):
        scores = self._grade(
            "Status Update", "Status Update",
            response="Your application number 123456 is approved.",
            required=["123456", "approved"],
        )
        assert scores["response_coverage"] == 1.0

    def test_response_coverage_partial_match(self):
        scores = self._grade(
            "Status Update", "Status Update",
            response="Your application is being reviewed.",
            required=["123456", "approved"],
        )
        assert scores["response_coverage"] == 0.0

    def test_no_required_substrings_omits_coverage_score(self):
        scores = self._grade("Status Update", "Status Update")
        assert "response_coverage" not in scores


# ---------------------------------------------------------------------------
# evals/evaluators.py — run_level_grader (no LLM)
# ---------------------------------------------------------------------------

class TestRunLevelGrader:
    def _make_item_result(self, accuracy=None, coverage=None):
        """Build a minimal ExperimentItemResult-like object."""
        from langfuse.experiment import Evaluation, ExperimentItemResult
        evals = []
        if accuracy is not None:
            evals.append(Evaluation(name="category_accuracy", value=accuracy))
        if coverage is not None:
            evals.append(Evaluation(name="response_coverage", value=coverage))
        return ExperimentItemResult(
            item={"input": {}, "expected_output": {}, "metadata": {}},
            output={},
            evaluations=evals,
            trace_id=None,
            dataset_run_id=None,
        )

    def test_mean_accuracy_computed_correctly(self):
        from evals.evaluators import run_level_grader
        results = [
            self._make_item_result(accuracy=1.0),
            self._make_item_result(accuracy=0.0),
            self._make_item_result(accuracy=1.0),
        ]
        scores = {e.name: e.value for e in run_level_grader(item_results=results)}
        assert scores["category_accuracy_mean"] == pytest.approx(2 / 3, rel=1e-4)

    def test_empty_results_returns_empty(self):
        from evals.evaluators import run_level_grader
        assert run_level_grader(item_results=[]) == []

    def test_handles_missing_coverage_scores_gracefully(self):
        from evals.evaluators import run_level_grader
        results = [self._make_item_result(accuracy=1.0)]
        scores = {e.name: e.value for e in run_level_grader(item_results=results)}
        assert "response_coverage_mean" not in scores


# ---------------------------------------------------------------------------
# LangGraph graph structure test
# ---------------------------------------------------------------------------

class TestGraphStructure:
    def test_graph_has_all_expected_nodes(self):
        from agent_flow import graph
        nodes = set(graph.nodes.keys())
        expected = {"classify", "route", "identifier_check", "status_update",
                    "status_response", "validate_documents", "new_application_response"}
        assert expected.issubset(nodes)

    def test_graph_compiles_without_error(self):
        from langgraph.graph import StateGraph
        from agent_flow import graph
        # A compiled graph has an invoke method
        assert callable(graph.invoke)


# ---------------------------------------------------------------------------
# LangGraph graph — mocked LLM end-to-end (no real API calls)
# ---------------------------------------------------------------------------

class TestGraphWithMockedLLM:
    """Run the full LangGraph pipeline with a patched LLM so no API calls are made."""

    def _make_mock_llm_response(self, content: str):
        mock_response = MagicMock()
        mock_response.content = content
        return mock_response

    def _make_mcp_mock(self, tool_return_data: dict) -> AsyncMock:
        """Build an AsyncMock for a FastMCP client.

        The FastMCP client is used directly as an async context manager AND
        has call_tool called on it (not on __aenter__'s return value):
            async with client:
                result = await client.call_tool(...)
        So the mock itself must be an AsyncMock with call_tool as an AsyncMock.
        """
        mock = AsyncMock()
        mock.call_tool = AsyncMock(return_value=MagicMock(data=tool_return_data))
        return mock

    def test_status_update_path_with_id(self):
        """Mocked classify → route → identifier_check stub → status_update stub → status_response.

        Note: the graph fans out from 'route' to BOTH branches simultaneously
        (unconditional edges), so new_application_response.llm must also be patched.
        """
        with patch("agents.classify_agent.llm") as mock_llm, \
             patch("agents.status_response.llm") as mock_llm_sr, \
             patch("agents.new_application_response.llm") as mock_llm_na, \
             patch("agents.identifier_check.client", new=self._make_mcp_mock({"application_id": "123456"})), \
             patch("agents.status_update.client", new=self._make_mcp_mock({"application_status": "approved"})):

            mock_llm.invoke.return_value = self._make_mock_llm_response("Status Update")
            mock_llm_sr.invoke.return_value = self._make_mock_llm_response(
                "Thank you Jane. Application 123456 is approved."
            )
            mock_llm_na.invoke.return_value = self._make_mock_llm_response("N/A")

            from agent_flow import graph
            result = asyncio.run(graph.ainvoke({
                "email": "My application number is 123456. What is the status?",
                "attachments": [],
            }))

        assert result["category"] == "Status Update"
        assert "draft_response" in result

    def test_new_application_path_with_docs(self):
        """Mocked classify → route → validate_documents → new_application_response."""
        with patch("agents.classify_agent.llm") as mock_llm, \
             patch("agents.new_application_response.llm") as mock_llm_na, \
             patch("agents.status_response.llm") as mock_llm_sr, \
             patch("agents.identifier_check.client", new=self._make_mcp_mock({"application_id": None})), \
             patch("agents.status_update.client", new=self._make_mcp_mock({})):

            mock_llm.invoke.return_value = self._make_mock_llm_response("New Application")
            mock_llm_na.invoke.return_value = self._make_mock_llm_response(
                "Thank you Alex. Your application ID is 112233. Processing takes 10 days."
            )
            mock_llm_sr.invoke.return_value = self._make_mock_llm_response("N/A")

            from agent_flow import graph
            result = asyncio.run(graph.ainvoke({
                "email": "I'd like to submit a new mortgage application.",
                "attachments": ["financial_documents.pdf"],
            }))

        assert result["category"] == "New Application"
        assert result["documents_validated"] is True
        assert result["new_application_response"] != ""
