"""Experiment runner for the email agent.

Mirrors the reference implementation's evaluate.py + run_experiment_with_trace_evals():
  1. Fetches the golden dataset from Langfuse
  2. Runs langfuse.run_experiment() which:
       - Invokes the email agent task per item (with automatic tracing)
       - Runs item-level evaluators (deterministic + LLM-as-judge)
       - Runs run-level aggregator
  3. Prints a summary table of scores

Langfuse v4 API: langfuse.run_experiment() handles dataset loop + tracing automatically.
The task function receives each dataset item and returns output; the CallbackHandler
passed inside the task auto-instruments all LangGraph nodes via OTEL.

Usage:
    python evals/run_experiment.py --experiment-name smoke-test-1

Dependencies:
    The MCP server must be running (default http://localhost:8000/mcp) for
    identifier_check and status_update tool calls. Start it with:
        cd mcp_server && python main.py
"""

import asyncio
import os
import sys

import click
from rich.console import Console
from rich.table import Table

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent_flow import graph
from evals.evaluators import (
    category_accuracy_grader,
    response_quality_evaluator,
    run_level_grader,
)
from langfuse_config import get_callback_handler, get_langfuse_client

DATASET_NAME = "email-agent-golden-set"


# ---------------------------------------------------------------------------
# Task function — mirrors AmlInvestigationTask.__call__() in the reference
# ---------------------------------------------------------------------------

async def _email_agent_task_async(item, **kwargs) -> dict:
    """Async core: run the email agent and return output dict."""
    input_data = item["input"] if isinstance(item, dict) else item.input

    # CallbackHandler auto-instruments LangGraph nodes as OTEL child spans.
    # In Langfuse v4, run_experiment() creates the parent OTEL span; the
    # CallbackHandler nests under it automatically via OTEL context propagation.
    handler = get_callback_handler()

    result = await graph.ainvoke(
        {
            "email": input_data.get("email", ""),
            "attachments": input_data.get("attachments", []),
        },
        config={"callbacks": [handler]},
    )

    handler.flush()

    return {
        "category": result.get("category"),
        "draft_response": result.get("draft_response", ""),
        "new_application_response": result.get("new_application_response", ""),
        "application_id": result.get("application_id"),
        "documents_validated": result.get("documents_validated"),
    }


def email_agent_task(*, item, **kwargs) -> dict:
    """Sync wrapper around the async agent task.

    Langfuse v4's run_experiment() supports async tasks natively; this sync wrapper
    exists as a fallback for environments where asyncio.run() is needed.
    """
    return asyncio.run(_email_agent_task_async(item, **kwargs))


# ---------------------------------------------------------------------------
# Display helpers — mirror reference's display_metrics_table
# ---------------------------------------------------------------------------

def _display_results(result, console: Console, experiment_name: str) -> None:
    """Print per-item and run-level summary tables."""

    console.print(f"\n[bold cyan]📋 Item-Level Results — {experiment_name}[/bold cyan]\n")
    item_table = Table(show_header=True, header_style="bold magenta")
    item_table.add_column("Item ID", style="cyan", no_wrap=True)
    item_table.add_column("Category (predicted)", style="white")
    item_table.add_column("category_accuracy", justify="right")
    item_table.add_column("response_coverage", justify="right")
    item_table.add_column("response_quality", justify="right")
    item_table.add_column("Error", style="red")

    for r in result.item_results:
        item_id = "—"
        try:
            meta = r.item["metadata"] if isinstance(r.item, dict) else (r.item.metadata or {})
            item_id = (meta or {}).get("id", item_id)
        except Exception:
            pass

        predicted_cat = (r.output or {}).get("category") or "—" if r.output else "—"
        scores_by_name = {e.name: e.value for e in (r.evaluations or [])}
        error_str = ""
        if r.output is None:
            error_str = "task failed"

        item_table.add_row(
            item_id,
            predicted_cat,
            f"{scores_by_name.get('category_accuracy', '—'):.2f}" if "category_accuracy" in scores_by_name else "—",
            f"{scores_by_name.get('response_coverage', '—'):.2f}" if "response_coverage" in scores_by_name else "—",
            f"{scores_by_name.get('response_quality', '—'):.2f}" if "response_quality" in scores_by_name else "—",
            error_str,
        )

    console.print(item_table)

    # Run-level aggregates
    if result.run_evaluations:
        console.print("\n[bold green]📊 Run-Level Aggregate Metrics[/bold green]\n")
        run_table = Table(show_header=True, header_style="bold green")
        run_table.add_column("Metric", style="green")
        run_table.add_column("Value", justify="right")
        run_table.add_column("Comment")
        for e in result.run_evaluations:
            run_table.add_row(e.name, f"{e.value:.4f}", e.comment or "")
        console.print(run_table)

    if hasattr(result, "dataset_run_url") and result.dataset_run_url:
        console.print(f"\n🔗 Langfuse run URL: [link]{result.dataset_run_url}[/link]")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

@click.command()
@click.option(
    "--experiment-name",
    required=True,
    help="Name for this experiment run (e.g. 'smoke-test-1'). Appears in Langfuse UI.",
)
@click.option(
    "--dataset-name",
    default=DATASET_NAME,
    show_default=True,
    help="Langfuse dataset name to run against.",
)
def cli(experiment_name: str, dataset_name: str) -> None:
    """Run the email agent evaluation experiment.

    Uses langfuse.run_experiment() which loops over dataset items, runs the agent,
    auto-instruments traces, and submits all evaluator scores. Mirrors the reference's
    evaluate.py + run_experiment_with_trace_evals() pattern.
    """
    console = Console()
    langfuse_client = get_langfuse_client()

    console.print(f"\n[bold]Experiment:[/bold] {experiment_name}")
    console.print(f"[bold]Dataset:[/bold]    {dataset_name}\n")

    # Fetch dataset items from Langfuse
    try:
        dataset = langfuse_client.get_dataset(dataset_name)
    except Exception as exc:
        console.print(f"[red]Failed to fetch dataset '{dataset_name}': {exc}[/red]")
        console.print("Run [cyan]python evals/create_dataset.py[/cyan] first.")
        raise SystemExit(1)

    items = dataset.items
    console.print(f"Found [cyan]{len(items)}[/cyan] items. Running experiment...\n")

    # Run experiment — mirrors reference's run_experiment_with_trace_evals()
    result = langfuse_client.run_experiment(
        name=experiment_name,
        data=items,
        task=email_agent_task,
        evaluators=[category_accuracy_grader, response_quality_evaluator],
        run_evaluators=[run_level_grader],
        metadata={"dataset": dataset_name},
    )

    # Display results
    _display_results(result, console, experiment_name)

    langfuse_client.flush()

    successful = sum(1 for r in result.item_results if r.output is not None)
    console.print(
        f"\n✅ Experiment [bold]{experiment_name}[/bold] complete. "
        f"{successful}/{len(result.item_results)} items succeeded. "
        "Results uploaded to Langfuse."
    )


if __name__ == "__main__":
    cli()
