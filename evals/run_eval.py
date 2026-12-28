"""Automated evaluation & Cold-vs-Warm Semantic Cache benchmark runner (Week 2.2).

Run standard cold eval:
    python evals/run_eval.py

Run Cold vs Warm Semantic Cache benchmark (for README metrics):
    python evals/run_eval.py --benchmark-cache
"""

from __future__ import annotations

import argparse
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


def evaluate_case(agent: VeriFinAgent, case: dict, use_cache: bool = True) -> dict:
    """Run a single golden test case and compute deterministic accuracy checks."""
    try:
        res = agent.query(case["question"], use_cache=use_cache)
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
            "cache_hit": False,
            "fallback_used": False,
            "latency_ms": 0.0,
            "provider": "error",
            "error": str(exc),
        }

    route_ok = res.route_used == case["expected_route"]
    abstain_ok = res.abstained == case["expect_abstain"]

    # Check expected numbers appear in answer or SQL results (supports dot & Indonesian comma)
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
        "cache_hit": res.cache_hit,
        "fallback_used": res.fallback_used,
        "latency_ms": res.latency_ms,
        "provider": res.provider,
    }


def _summarize(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    cache_hits = sum(1 for r in results if r.get("cache_hit"))
    latencies = [r["latency_ms"] for r in results]
    p95 = (
        statistics.quantiles(latencies, n=20)[-1]
        if len(latencies) >= 2
        else (latencies[0] if latencies else 0.0)
    )
    return {
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate_pct": round((passed / total) * 100.0, 2) if total else 0.0,
        "cache_hits": cache_hits,
        "cache_hit_rate_pct": round((cache_hits / total) * 100.0, 2) if total else 0.0,
        "avg_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "p95_latency_ms": round(p95, 2),
    }


def _render_table(title: str, results: list[dict]) -> None:
    table = Table(title=title)
    table.add_column("ID")
    table.add_column("Route (Exp/Act)")
    table.add_column("Nums")
    table.add_column("Cite")
    table.add_column("Abstain")
    table.add_column("Cache")
    table.add_column("Latency (ms)", justify="right")
    table.add_column("Pass")

    for r in results:
        table.add_row(
            r["id"],
            f"{r['route_expected']}/{r['route_actual']}",
            "OK" if r["nums_ok"] else "FAIL",
            "OK" if r["citation_ok"] else "FAIL",
            "OK" if r["abstain_ok"] else "FAIL",
            "[cyan]HIT[/cyan]" if r.get("cache_hit") else "MISS",
            f"{r['latency_ms']:.1f}",
            "[green]PASS[/green]" if r["passed"] else "[red]FAIL[/red]",
        )
    console.print(table)


def _run_pass(
    agent: VeriFinAgent,
    cases: list[dict],
    label: str,
    pace_seconds: float,
    use_cache: bool = True,
) -> list[dict]:
    results: list[dict] = []
    console.print(f"\n[bold magenta]=== {label} ===[/bold magenta]")
    for idx, case in enumerate(cases):
        console.print(f"Evaluating [cyan]{case['id']}[/cyan]: {case['question']}")
        results.append(evaluate_case(agent, case, use_cache=use_cache))
        if pace_seconds > 0 and idx < len(cases) - 1:
            time.sleep(pace_seconds)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VeriFin Golden Evaluation & Cache Benchmark")
    parser.add_argument(
        "--benchmark-cache",
        action="store_true",
        help="Run Pass 1 (Cold) followed by Pass 2 (Warm Semantic Cache) and compare latency.",
    )
    parser.add_argument(
        "--keep-cache",
        action="store_true",
        help="Do not clear existing semantic cache before running Pass 1.",
    )
    args = parser.parse_args()

    settings.ensure_dirs()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    warehouse = FinancialWarehouse()
    vector_store = NarrativeVectorStore()
    agent = VeriFinAgent(warehouse=warehouse, vector_store=vector_store)

    try:
        if not args.keep_cache and agent.cache is not None:
            agent.cache.clear()

        cold_results = _run_pass(
            agent, cases, label="Pass 1 — Cold (Model Routing)", pace_seconds=1.0, use_cache=True
        )
        _render_table("VeriFin Golden Evaluation — Pass 1 (Cold)", cold_results)
        cold_summary = _summarize(cold_results)

        report: dict = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            **cold_summary,
            "details": cold_results,
        }

        if args.benchmark_cache:
            warm_results = _run_pass(
                agent,
                cases,
                label="Pass 2 — Warm (Semantic Cache)",
                pace_seconds=0.0,
                use_cache=True,
            )
            _render_table("VeriFin Golden Evaluation — Pass 2 (Warm Semantic Cache)", warm_results)
            warm_summary = _summarize(warm_results)

            cold_p95 = cold_summary["p95_latency_ms"]
            warm_p95 = warm_summary["p95_latency_ms"]
            p95_reduction = (
                round(((cold_p95 - warm_p95) / cold_p95) * 100.0, 2) if cold_p95 > 0 else 0.0
            )

            cmp_table = Table(title="Cold vs Warm Semantic Cache Benchmark")
            cmp_table.add_column("Metric")
            cmp_table.add_column("Pass 1 (Cold)", justify="right")
            cmp_table.add_column("Pass 2 (Warm Cache)", justify="right")
            cmp_table.add_row(
                "Pass Rate",
                f"{cold_summary['passed_cases']}/{cold_summary['total_cases']} ({cold_summary['pass_rate_pct']}%)",
                f"{warm_summary['passed_cases']}/{warm_summary['total_cases']} ({warm_summary['pass_rate_pct']}%)",
            )
            cmp_table.add_row(
                "Cache Hit Rate",
                f"{cold_summary['cache_hit_rate_pct']}%",
                f"[cyan]{warm_summary['cache_hit_rate_pct']}%[/cyan]",
            )
            cmp_table.add_row(
                "Avg Latency (ms)",
                f"{cold_summary['avg_latency_ms']:.1f} ms",
                f"[green]{warm_summary['avg_latency_ms']:.1f} ms[/green]",
            )
            cmp_table.add_row(
                "p95 Latency (ms)",
                f"{cold_p95:.1f} ms",
                f"[green]{warm_p95:.1f} ms (-{p95_reduction}%)[/green]",
            )
            console.print("\n")
            console.print(cmp_table)

            report["warm_summary"] = warm_summary
            report["p95_latency_reduction_pct"] = p95_reduction
            report["warm_details"] = warm_results
    finally:
        warehouse.close()
        vector_store.close()

    out_file = REPORT_DIR / f"eval_report_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}.json"
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    console.print(
        f"\n[bold]Cold Pass Rate:[/bold] {cold_summary['passed_cases']}/{cold_summary['total_cases']} "
        f"({cold_summary['pass_rate_pct']}%) | [bold]Cold p95 Latency:[/bold] {cold_summary['p95_latency_ms']} ms"
    )
    console.print(f"Saved report to [green]{out_file}[/green]")


if __name__ == "__main__":
    main()
