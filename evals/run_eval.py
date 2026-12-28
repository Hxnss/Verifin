"""Starter automated evaluation runner for VeriFin (Week 2).

Run with:
    .venv/bin/python evals/run_eval.py
"""

from __future__ import annotations

import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

from verifin.agent.orchestrator import VeriFinAgent
from verifin.config import settings
from verifin.storage.vector_store import NarrativeVectorStore
from verifin.storage.warehouse import FinancialWarehouse

DATASET_PATH = Path(__file__).parent / "golden_dataset.json"
REPORT_DIR = Path("data/evals")
console = Console()


def evaluate_case(agent: VeriFinAgent, case: dict) -> dict:
    """Run a single golden test case and compute deterministic accuracy checks."""
    try:
        res = agent.query(case["question"])
    except Exception as exc:  # noqa: BLE001
        return {
            "id": case["id"],
            "category": case["category"],
            "route_expected": case["expected_route"],
            "route_actual": "error",
            "route_ok": False,
            "abstain_ok": False,
            "nums_ok": False,
            "citation_ok": False,
            "passed": False,
            "latency_ms": 0.0,
            "provider": "error",
            "error": str(exc),
        }

    route_ok = res.route_used == case["expected_route"]
    abstain_ok = res.abstained == case["expect_abstain"]

    # Check expected numbers appear in answer or SQL results
    combined_text = (res.answer + " " + json.dumps(res.sql_result or [])).lower()
    expected_nums = case.get("expected_numbers", [])
    nums_ok = all(
        (str(num) in combined_text or str(num).replace(".", ",") in combined_text)
        for num in expected_nums
    )

    # Check expected source docs appear in citations
    cited_docs = {c.source_doc for c in res.citations}
    expected_sources = case.get("expected_sources", [])
    citation_ok = (
        True if not expected_sources else any(src in cited_docs for src in expected_sources)
    )

    passed = abstain_ok and (abstain_ok if case["expect_abstain"] else (nums_ok and citation_ok))
    return {
        "id": case["id"],
        "category": case["category"],
        "route_expected": case["expected_route"],
        "route_actual": res.route_used,
        "route_ok": route_ok,
        "abstain_ok": abstain_ok,
        "nums_ok": nums_ok,
        "citation_ok": citation_ok,
        "passed": passed,
        "latency_ms": res.latency_ms,
        "provider": res.provider,
    }


def main() -> None:
    settings.ensure_dirs()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    agent = VeriFinAgent(warehouse=warehouse, vector_store=vector_store)

    results: list[dict] = []
    try:
        for idx, case in enumerate(cases):
            console.print(f"Evaluating [cyan]{case['id']}[/cyan]: {case['question']}")
            results.append(evaluate_case(agent, case))
            if idx < len(cases) - 1:
                time.sleep(1.0)
    finally:
        warehouse.close()
        vector_store.close()

    # Render summary table
    table = Table(title="VeriFin Golden Evaluation Results")
    table.add_column("ID")
    table.add_column("Route (Exp/Act)")
    table.add_column("Nums")
    table.add_column("Cite")
    table.add_column("Abstain")
    table.add_column("Latency (ms)", justify="right")
    table.add_column("Pass")

    for r in results:
        table.add_row(
            r["id"],
            f"{r['route_expected']}/{r['route_actual']}",
            "OK" if r["nums_ok"] else "FAIL",
            "OK" if r["citation_ok"] else "FAIL",
            "OK" if r["abstain_ok"] else "FAIL",
            f"{r['latency_ms']:.0f}",
            "[green]PASS[/green]" if r["passed"] else "[red]FAIL[/red]",
        )
    console.print(table)

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    latencies = [r["latency_ms"] for r in results]
    p95 = (
        statistics.quantiles(latencies, n=20)[-1]
        if len(latencies) >= 2
        else (latencies[0] if latencies else 0.0)
    )

    summary = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate_pct": round((passed / total) * 100.0, 2) if total else 0.0,
        "avg_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "p95_latency_ms": round(p95, 2),
        "details": results,
    }

    out_file = REPORT_DIR / f"eval_report_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.json"
    out_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(
        f"\n[bold]Pass Rate:[/bold] {passed}/{total} ({summary['pass_rate_pct']}%) | "
        f"[bold]p95 Latency:[/bold] {summary['p95_latency_ms']} ms"
    )
    console.print(f"Saved report to [green]{out_file}[/green]")


if __name__ == "__main__":
    main()
