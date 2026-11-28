"""Reconcile WP3 output and generate the conditional 2036 shortlist summary."""
from __future__ import annotations

import argparse
import hashlib
import json
from decimal import Decimal, localcontext
from itertools import product
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DECISION = ROOT / "decision"
RESEARCH = ROOT / "research/g6_3"
STRESS = RESEARCH / "2026-11-27-wp3-allocation-stress"
EXITS = RESEARCH / "2026-11-28-wp3-exit-sip"
COVERAGE = RESEARCH / "2026-11-27-exact-date-coverage/coverage_v1.json"
G3 = ROOT / "research/stage512/2026-11-04/g3_outcome_contract_v1.json"
OUT = DECISION / "decision_summary.json"
ROUTES = ("lic", "bond", "accrual_in_net_receivables", "market_value_includes_accrual")
STATUS = {"live_quote": "DEFERRED", "paid_silver_history": "DEFERRED",
          "rbi_tbill_payment_timing": "OPEN", "investment_authorization": "NO_GO"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def value_range(values):
    samples = list(values)
    return [min(samples), max(samples)]


def reconcile_rows(stress, plan, exits, policies, floor, stretch):
    expected = set(product(plan["scenario_ids"], ROUTES, policies))
    entries = {(r["scenario"], r["route"], r["allocation"]): r for r in exits["results"]}
    require(set(entries) == expected and len(entries) == len(exits["results"]), "missing or duplicate WP3 comparisons")
    original = {(r["scenario"], r["route"], r["policy"]): r for r in stress["forward"]}
    require(len(original) == len(stress["forward"]), "duplicate original stress cases")
    seen_anchors = set()
    rows = {}
    counts = {"paired": len(entries), "funding_shortfalls": 0, "sip_crossings": 0, "tested_sip_levels": 0}
    for (scenario, route, policy), entry in entries.items():
        require([r["payments"] for r in entry["exits"]] == [120, 122], "incomplete exit pair")
        inflation = Decimal(entry["inflation"])
        for row in entry["exits"]:
            h = row["payments"]
            require(row["end"] == ("2036-10-31" if h == 120 else "2036-12-31"), "wrong exit date")
            factor = (1 + inflation) ** (Decimal(h) / 12)
            real, nominal = map(Decimal, (row["base_after_tax_real"], row["base_after_tax_nominal"]))
            require(abs(nominal / factor - real) <= Decimal("0.01"), "real and nominal wealth diverge")
            require(abs(Decimal(row["base_real_shortfall"]) - max(Decimal(0), floor - real)) <= Decimal("0.01"),
                    "real floor shortfall changed")
            counts["funding_shortfalls"] += real < floor
            needed = row["break_even"]
            require(needed["status"] == "VERIFIED_ADJACENT_CROSSING", "SIP crossing missing")
            require(needed["starting_sip"] == needed["preceding_sip"] + 1
                    and Decimal(needed["cash_at_preceding_sip"]) < floor * factor <= Decimal(needed["cash_at_crossing"]),
                    "SIP bracket misses the exact floor")
            counts["sip_crossings"] += 1
            counts["tested_sip_levels"] += needed["tested_levels"]
            if h == 120 or scenario == "joint_shock_october":
                k = ("joint_shock_december" if h == 122 else scenario, route, policy)
                anchored = original[k]
                require(real == Decimal(anchored["after_tax_real"]) and
                        row["base_monthly_max_drawdown"] == anchored["monthly_max_drawdown"], "WP3 reference drifted")
                seen_anchors.add(k)
            rows[h, scenario, route, policy] = {
                "real": real, "nominal": nominal, "floor_gap": max(Decimal(0), floor - real),
                "stretch_gap": max(Decimal(0), stretch - real), "sip": needed["starting_sip"],
                "drawdown": Decimal(row["base_monthly_max_drawdown"]["percent"]),
            }
        paired = entry["base_sip_exit_comparison"]
        delta = rows[122, scenario, route, policy]["real"] - rows[120, scenario, route, policy]["real"]
        attributed = Decimal(paired["exit_timing_effect_at_120_payments"]) + Decimal(
            paired["two_additional_payments_effect_at_december_exit"])
        require(abs(delta - attributed) <= Decimal("0.02"), "exit and funding changes do not reconcile")
    require(seen_anchors == set(original), "original forward stress cases excluded")
    return rows, counts


def endpoints(rows, policies, scenarios, months):
    """Compare policies only against alternatives facing the same route, path and date."""
    regrets = {policy: {} for policy in policies}
    for scenario, route in product(scenarios, ROUTES):
        best = max(rows[months, scenario, route, policy]["real"] for policy in policies)
        for policy in policies:
            regrets[policy][scenario, route] = best - rows[months, scenario, route, policy]["real"]
    result = {}
    for policy in policies:
        cases = {key: rows[months, *key, policy] for key in product(scenarios, ROUTES)}
        best_case = [row for (scenario, _), row in cases.items() if scenario == "reference"]
        worst_key = min(cases, key=lambda key: cases[key]["real"])
        drawdown_key = max(cases, key=lambda key: cases[key]["drawdown"])
        regret_key = max(regrets[policy], key=regrets[policy].__getitem__)
        worst, peak = cases[worst_key], cases[drawdown_key]
        result[policy] = {
            "reference_nominal_after_tax_inr": value_range(r["nominal"] for r in best_case),
            "reference_real_after_tax_inr": value_range(r["real"] for r in best_case),
            "reference_stretch_shortfall_inr": value_range(r["stretch_gap"] for r in best_case),
            "reference_sip_inr": value_range(r["sip"] for r in best_case),
            "late_equity_shock_sip_inr": value_range(cases["late_equity_shock", route]["sip"] for route in ROUTES),
            "worst_named_ending_wealth": {"scenario": worst_key[0], "route": worst_key[1],
                                          "real_inr": worst["real"], "floor_shortfall_inr": worst["floor_gap"]},
            "worst_named_drawdown": {"scenario": drawdown_key[0], "route": drawdown_key[1], "percent": peak["drawdown"]},
            "max_same_case_regret": {"scenario": regret_key[0], "route": regret_key[1], "real_inr": regrets[policy][regret_key]},
            "max_regret_without_late_equity_shock_inr": max(value for (scenario, _), value in regrets[policy].items()
                                                            if scenario != "late_equity_shock"),
        }
    return result


def build():
    paths = [STRESS / "protocol_v1.json", STRESS / "results_v1.json", EXITS / "protocol_v1.json",
             EXITS / "results_v1.json", G3, COVERAGE]
    policy, stress, plan, exits, contract, coverage = map(read, paths)
    for evidence in (policy["evidence"], plan["evidence"], exits, stress, coverage):
        require(all(evidence[k] == v for k, v in STATUS.items()), "evidence disposition changed")
    require(stress["probability_qualified"] is False and exits["probability_qualified"] is False
            and exits["executable_allocation"] is False, "unqualified decision input exposed")
    require(tuple(policy["sovereign_routes"]) == ROUTES, "both SBI treatments are required")
    targets = {row["target_id"]: Decimal(row["real_amount_inr_2026"]) for row in contract["targets"]}
    floor, stretch = targets["planning_floor"], targets["stretch_goal"]
    require(Decimal(plan["target_real_after_tax_inr"]) == floor, "floor differs from mandate")
    fixture = contract["illustrative_cashflow_fixture"]
    upfront = Decimal(fixture["initial_contribution_inr_at_month_0"])
    sip = Decimal(fixture["first_monthly_contribution_inr"])
    step = Decimal(fixture["annual_step_up_fraction"])
    require(sip == Decimal(plan["base_sip_inr"]) and sip == Decimal(exits["base_starting_sip"]), "SIP baseline disagrees")
    policies = policy["policies"]
    rows, counts = reconcile_rows(stress, plan, exits, policies, floor, stretch)
    require(counts["funding_shortfalls"] == len(rows), "a tested strategy now reaches the floor, reopen decision")
    budgets = {}
    for name, weights in policies.items():
        fractions = {k: Decimal(v) for k, v in weights.items()}
        require(set(fractions) == {"equity", "gilt", "gold"} and sum(fractions.values()) == 1, "allocation changed")
        budgets[name] = {"weights": fractions, "initial_inr": {k: v * upfront for k, v in fractions.items()},
                         "starting_sip_inr": {k: v * sip for k, v in fractions.items()},
                         "second_year_sip_inr": {k: v * sip * (1 + step) for k, v in fractions.items()}}
    paired = {str(h): endpoints(rows, policies, plan["scenario_ids"], h) for h in (120, 122)}
    december = paired["122"]
    priorities = {
        "smallest_worst_named_drawdown": min(policies, key=lambda p: december[p]["worst_named_drawdown"]["percent"]),
        "smallest_worst_same_case_regret": min(policies, key=lambda p: december[p]["max_same_case_regret"]["real_inr"]),
        "largest_reference_floor_progress": max(policies, key=lambda p: december[p]["reference_real_after_tax_inr"][1]),
        "smallest_worst_regret_without_late_shock": min(policies, key=lambda p: december[p]["max_regret_without_late_equity_shock_inr"]),
    }
    history = stress["historical"]
    silver_deltas = {}
    for route in ("lic", "sbi"):
        base, silver = [next(r for r in history if r["scenario"] == "matched_full"
                            and r["route"] == route and r["policy"] == name)
                        for name in ("diversified", "diversified_silver")]
        require((base["first_observed"], base["last_observed"], base["payments"]) ==
                (silver["first_observed"], silver["last_observed"], 48), "silver test sample changed")
        silver_deltas[route] = {"real_wealth_inr": Decimal(silver["after_tax_real"]) - Decimal(base["after_tax_real"]),
                                "drawdown_pp": Decimal(silver["monthly_max_drawdown"]["percent"]) -
                                Decimal(base["monthly_max_drawdown"]["percent"])}
    source_paths = [*paths, Path(__file__).resolve()]
    return {
        "id": "G6.3-WP4-SHORTLIST-2026-11-28", "decision_status": "NO_GO", **STATUS,
        "scope": "Audited conditional research shortlist", "probability_qualified": False, "executable_shortlist": False,
        "separate_reviewer_signoff": "OPEN", "floor_real_inr": floor, "stretch_real_inr": stretch,
        "candidate_screen_rows": len(coverage["candidate_inclusion"]),
        "sovereign_routes": list(ROUTES), "verification": {**counts, "original_forward": len(stress["forward"]),
                                                          "original_historical": len(history)},
        "funding_budgets": budgets, "exit_metrics": paired, "december_leaders_by_objective": priorities,
        "silver_nav_diagnostic": silver_deltas,
        "sources": [{"path": path.relative_to(ROOT).as_posix(),
                     "sha256_lf": hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
                    for path in source_paths],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with localcontext() as context:
        context.prec = 42
        summary = build()
    payload = json.dumps(summary, indent=2, default=str) + "\n"
    if args.check:
        require(OUT.read_text(encoding="utf-8") == payload, "conditional decision summary differs")
    else:
        OUT.write_text(payload, encoding="utf-8", newline="\n")
    count = summary["verification"]
    print(f"PASS: {count['paired']} exit pairs, {count['sip_crossings']} crossings, three conditional budgets. NO_GO.")


if __name__ == "__main__":
    main()
