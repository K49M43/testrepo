"""Compare paired 2036 exits and bracket the starting SIP for the real floor."""
from __future__ import annotations

import argparse
import json
from decimal import ROUND_HALF_EVEN, localcontext
from functools import cache
from pathlib import Path

from audit_g6_3_exact_date_coverage import provenance
from g6_3_wp2_dated import CONTRACT_PATH, D, ROOT, cpi_factor, read, reference_funding, require, rounded, simulate
from g6_3_wp3_allocation_stress import PROTOCOL as STRESS_PROTOCOL, drawdown, load_stress_model, portfolio_weights, snapshots


DIR = ROOT / "research/g6_3/2026-11-28-wp3-exit-sip"
PROTOCOL = DIR / "protocol_v1.json"
OUT = DIR / "results_v1.json"
PROTOCOL_COMMIT = "e635152f7388e9a45fad120d3780d4f909ad4223"


def scaled_funding(reference, starting_sip, base_sip):
    require(type(starting_sip) is int and starting_sip >= 0 and base_sip > 0, "SIP must be nonnegative whole rupees")
    factor = D(starting_sip) / base_sip
    return [reference[0], *((day, (amount * factor).quantize(D("0.000000001"), rounding=ROUND_HALF_EVEN))
                            for day, amount in reference[1:] if starting_sip)]


def crossing(value, floor, base, step, cap):
    """Bracket a local crossing with an absolute one-rupee predecessor."""
    require(0 < base <= cap and step > 0, "invalid SIP search bounds")
    tested = {}

    def evaluate(sip):
        if sip not in tested:
            tested[sip] = value(sip)
        return tested[sip]

    lo = hi = base
    if evaluate(base) >= floor:
        lo = 0
        if evaluate(lo) >= floor:
            hi = 0
    else:
        while hi < cap and evaluate(hi) < floor:
            lo = hi
            hi = min(cap, hi + step)
    if evaluate(hi) < floor:
        return {"status": "NO_CROSSING_AT_TESTED_LEVELS", "highest_tested_sip": hi,
                "cash_at_highest_tested_sip": str(tested[hi]), "tested_levels": len(tested)}
    anchor = (lo, hi)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if evaluate(mid) < floor:
            lo = mid
        else:
            hi = mid
    cash_prior = evaluate(hi - 1) if hi else None
    require(tested[hi] >= floor and (cash_prior is None or cash_prior < floor), "SIP crossing was not verified")
    ordered = sorted(tested.items())
    return {"status": "VERIFIED_ADJACENT_CROSSING", "starting_sip": hi, "increase_over_base_sip": hi - base,
            "preceding_sip": hi - 1 if hi else None, "cash_at_crossing": str(tested[hi]),
            "cash_at_preceding_sip": str(cash_prior) if cash_prior is not None else None,
            "anchor_low_sip": anchor[0], "anchor_high_sip": anchor[1], "tested_levels": len(tested),
            "decreases_between_tested_levels": sum(right[1] < left[1] for left, right in zip(ordered, ordered[1:]))}


def compare_cell(model, scenario, route, mix_name, mix, cfg):
    base = cfg["base_sip_inr"]
    target = D(cfg["target_real_after_tax_inr"])
    inflation = D(scenario["inflation"])
    rows, real_at_base = [], {}
    for months in cfg["base_exit_horizons"]:
        reference = reference_funding(model.schedule, months)
        policy = model.model_policy(reference, scenario)
        gilt, marks, maturities, bond = model.forward_market(scenario, reference, route, policy)
        weights = portfolio_weights(mix, gilt)
        factor = cpi_factor(inflation, months)

        def run(funding):
            return simulate(funding, weights, policy, marks, maturities, bond, model.costs)

        base_result = run(reference)
        nominal = base_result["cash"]
        real = nominal / factor
        real_at_base[months] = real

        def value(sip):
            return nominal if sip == base else run(scaled_funding(reference, sip, base))["cash"]

        needed = crossing(value, target * factor, base, cfg["bracket_step_inr"], cfg["search_cap_inr"])
        if needed["status"] == "VERIFIED_ADJACENT_CROSSING":
            funded = scaled_funding(reference, needed["starting_sip"], base)
            needed["real_at_crossing"] = rounded(D(needed["cash_at_crossing"]) / factor)
            needed["total_contributed"] = rounded(sum(amount for _, amount in funded))
        rows.append({"payments": months, "end": policy.end.isoformat(), "base_total_contributed": rounded(
                         sum(amount for _, amount in reference)),
                     "base_after_tax_nominal": rounded(nominal), "base_after_tax_real": rounded(real),
                     "base_real_shortfall": rounded(max(D(0), target - real)),
                     "base_monthly_max_drawdown": drawdown(snapshots(base_result["trace"], reference, marks, nominal)),
                     "nominalized_floor": str(target * factor), "break_even": needed})
        if months == 122:
            same_payments = run(reference[:121])["cash"] / factor
            paired = {"december_real_with_only_120_payments": rounded(same_payments),
                      "exit_timing_effect_at_120_payments": rounded(same_payments - real_at_base[120]),
                      "two_additional_payments_effect_at_december_exit": rounded(real - same_payments),
                      "total_october_to_december_effect": rounded(real - real_at_base[120])}
    return {"scenario": scenario["id"], "route": route, "allocation": mix_name, "inflation": str(inflation),
            "exits": rows, "base_sip_exit_comparison": paired}


def build():
    cfg, contract = map(read, (PROTOCOL, CONTRACT_PATH))
    model = load_stress_model()
    require(model.protocol["evidence"] == cfg["evidence"], "evidence constraints changed")
    require(cfg["base_exit_horizons"] == [120, 122]
            and cfg["base_sip_inr"] == int(contract["illustrative_cashflow_fixture"]["first_monthly_contribution_inr"]),
            "WP3 exit or funding baseline changed")
    scenarios = {row["id"]: row for row in model.protocol["forward"]}
    joint_oct = {k: v for k, v in scenarios["joint_shock_october"].items() if k not in ("id", "payments")}
    joint_dec = {k: v for k, v in scenarios["joint_shock_december"].items() if k not in ("id", "payments")}
    require(joint_oct == joint_dec, "original joint shock assumptions diverge across exits")
    results = []
    for scenario in cfg["scenario_ids"]:
        for route in model.protocol["sovereign_routes"]:
            for name, mix in model.protocol["policies"].items():
                results.append(compare_cell(model, scenarios[scenario], route, name, mix, cfg))
    source_paths = (PROTOCOL, STRESS_PROTOCOL, CONTRACT_PATH, Path(__file__).resolve(),
                    ROOT / "decision/g6_3_wp3_allocation_stress.py",
                    ROOT / "decision/g6_3_wp2_dated.py", ROOT / "decision/audit_g6_3_wp3_exit_sip.py")
    return {"id": cfg["id"], "protocol_commit": PROTOCOL_COMMIT, "status": "DETERMINISTIC_FEASIBILITY_ONLY",
            "base_starting_sip": cfg["base_sip_inr"], "floor_real_inr": cfg["target_real_after_tax_inr"],
            "probability_qualified": False, "executable_allocation": False, **cfg["evidence"],
            "sources": [provenance(path) for path in source_paths], "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with localcontext() as context:
        context.prec = 42
        result = build()
    payload = json.dumps(result, indent=2) + "\n"
    if args.check:
        require(OUT.read_text(encoding="utf-8") == payload, "frozen exit and SIP results changed")
    else:
        OUT.write_text(payload, encoding="utf-8", newline="\n")
    verified = sum(row["break_even"]["status"] == "VERIFIED_ADJACENT_CROSSING"
                   for cell in result["results"] for row in cell["exits"])
    print(f"PASS: {len(result['results'])} paired exits, {verified} verified SIP crossings. NO_GO.")


if __name__ == "__main__":
    main()
