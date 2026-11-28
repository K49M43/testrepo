"""Check the exit/SIP protocol, exact threshold brackets and unchanged WP3 anchors."""
from __future__ import annotations

import hashlib
from decimal import ROUND_HALF_EVEN, Decimal as D, localcontext
from itertools import product

from g6_3_wp2_dated import read, reference_funding, require, simulate
from g6_3_wp3_allocation_stress import RESULTS as WP3_RESULTS, load_stress_model, portfolio_weights
from g6_3_wp3_exit_sip import OUT, PROTOCOL, PROTOCOL_COMMIT, crossing, scaled_funding


FROZEN_HASH = "f8e7f6ef4caf6c4d9b8502774be743fc2bf15bd34b5ab9b504e0689af041789d"
PAISA = D("0.01")


def near(left, right, label, tolerance=PAISA):
    require(abs(D(left) - D(right)) <= tolerance, f"{label}: {left} != {right}")


def boundary_checks(reference):
    require(scaled_funding(reference, 25000, 25000) == reference, "original funding no longer reproduces")
    require(scaled_funding(reference, 0, 25000) == reference[:1], "zero SIP must preserve only upfront cash")
    require(crossing(D, D("12.5"), 5, 3, 20)["starting_sip"] == 13, "whole-rupee crossing")
    require(crossing(D, D("5.0"), 5, 3, 20)["starting_sip"] == 5, "exact base crossing")
    require(crossing(D, D(0), 5, 3, 20)["starting_sip"] == 0, "zero crossing")
    require(crossing(D, D(30), 5, 3, 20)["status"] == "NO_CROSSING_AT_TESTED_LEVELS", "bounded no-crossing")


def audit():
    cfg, result, prior = map(read, (PROTOCOL, OUT, WP3_RESULTS))
    frozen = hashlib.sha256(PROTOCOL.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    require(frozen == FROZEN_HASH and result["protocol_commit"] == PROTOCOL_COMMIT, "frozen protocol changed")
    require(not result["probability_qualified"] and not result["executable_allocation"]
            and all(result[key] == value for key, value in cfg["evidence"].items()), "status changed")
    model = load_stress_model()
    base = cfg["base_sip_inr"]
    target = D(cfg["target_real_after_tax_inr"])
    scenarios = {s["id"]: s for s in model.protocol["forward"]}
    anchors = {(r["scenario"], r["route"], r["policy"]): r for r in prior["forward"]}
    expected = set(product(cfg["scenario_ids"], model.protocol["sovereign_routes"], model.protocol["policies"]))
    seen = set()
    boundary_checks(reference_funding(model.schedule, 122))
    verified = 0
    for cell in result["results"]:
        scenario, route, name = (cell[key] for key in ("scenario", "route", "allocation"))
        key = scenario, route, name
        require(key in expected and key not in seen, "unexpected or duplicate comparison")
        seen.add(key)
        require([r["payments"] for r in cell["exits"]] == [120, 122], "paired horizon missing")
        for row in cell["exits"]:
            months = row["payments"]
            reference = reference_funding(model.schedule, months)
            require(row["end"] == ("2036-10-31" if months == 120 else "2036-12-31"), "exit calendar changed")
            factor = (1 + D(cell["inflation"])) ** (D(months) / 12)
            nominal_floor = factor * target
            require(nominal_floor == D(row["nominalized_floor"]), "exact floor translation changed")
            near(row["base_total_contributed"], sum(amount for _, amount in reference), "baseline contributions")
            real = D(row["base_after_tax_nominal"]) / factor
            near(row["base_after_tax_real"], real, "base real conversion")
            near(row["base_real_shortfall"], max(D(0), target - real), "base floor shortfall")
            require(0 <= D(row["base_monthly_max_drawdown"]["percent"]) <= 100, "invalid drawdown")
            if months == 120 or scenario == "joint_shock_october":
                anchor = anchors[("joint_shock_december", route, name) if months == 122 else key]
                require(row["base_after_tax_real"] == anchor["after_tax_real"]
                        and row["base_monthly_max_drawdown"] == anchor["monthly_max_drawdown"],
                        "original stress outcome drifted")
            policy = model.model_policy(reference, scenarios[scenario])
            gilt, marks, maturities, bond = model.forward_market(scenarios[scenario], reference, route, policy)
            weights = portfolio_weights(model.protocol["policies"][name], gilt)

            def independent_run(sip):
                funding = [reference[0]]
                if sip:
                    for i, (day, _) in enumerate(reference[1:]):
                        payment = (D(sip) * D("1.10") ** (i // 12)).quantize(D("0.000000001"), rounding=ROUND_HALF_EVEN)
                        funding.append((day, payment))
                result = simulate(funding, weights, policy, marks, maturities, bond, model.costs)
                return result["cash"], sum(amount for _, amount in funding)

            cross = row["break_even"]
            if cross["status"] == "NO_CROSSING_AT_TESTED_LEVELS":
                require(cross["highest_tested_sip"] == cfg["search_cap_inr"], "search stopped below cap")
                cash, _ = independent_run(cross["highest_tested_sip"])
                require(cash == D(cross["cash_at_highest_tested_sip"]) < nominal_floor, "unverified cap")
                continue
            sip = cross["starting_sip"]
            require(cross["status"] == "VERIFIED_ADJACENT_CROSSING"
                    and 0 <= sip <= cfg["search_cap_inr"] and cross["increase_over_base_sip"] == sip - base,
                    "invalid SIP crossing")
            at, funded = independent_run(sip)
            require(at == D(cross["cash_at_crossing"]) >= nominal_floor, "passing SIP failed full ledger rerun")
            if sip:
                below, _ = independent_run(sip - 1)
                require(cross["preceding_sip"] == sip - 1
                        and below == D(cross["cash_at_preceding_sip"]) < nominal_floor,
                        "predecessor also passed or failed to reproduce")
            near(cross["real_at_crossing"], at / factor, "real wealth at break-even")
            near(cross["total_contributed"], funded, "required total contributions")
            verified += 1
        oct_row, dec_row = cell["exits"]
        diff = cell["base_sip_exit_comparison"]
        same = D(diff["december_real_with_only_120_payments"])
        near(diff["exit_timing_effect_at_120_payments"], same - D(oct_row["base_after_tax_real"]), "exit-only effect")
        near(diff["two_additional_payments_effect_at_december_exit"], D(dec_row["base_after_tax_real"]) - same, "extra-SIP effect")
        near(diff["total_october_to_december_effect"], D(dec_row["base_after_tax_real"]) - D(oct_row["base_after_tax_real"]),
             "combined effect")
    require(seen == expected, "incomplete paired grid")
    print(f"PASS: {len(seen)} paired comparisons and {verified} adjacent SIP thresholds verified.")


if __name__ == "__main__":
    with localcontext() as context:
        context.prec = 42
        audit()
