# G6.3 WP3 exit dates and break-even SIP

The [protocol](protocol_v1.json) was committed as `e635152` before generating results. It pairs 31 October and 31 December 2036 for the same six market and cost scenarios, three allocations, and four sovereign routes from the [allocation stress comparison](../2026-11-27-wp3-allocation-stress/README.md). The six scenarios preserve the original absolute shock dates across exits. Both SBI forward accrual cases stay in the grid.

## Starting monthly SIP required to reach ₹90 lakh real

Each cell shows **October → December**, with ranges spanning the four sovereign routes. The low-growth/high-inflation scenario uses 8% inflation. The remaining scenarios use 6%. All 144 adjacent crossings were verified across 2,396 tested levels, with no declines between consecutively sampled levels within a cell.

| Scenario | Defensive · 35/50/15 | Diversified · 65/20/15 | Growth · 80/10/10 |
| --- | ---: | ---: | ---: |
| Reference | ₹37,355–₹37,967 → ₹36,706–₹37,214 | ₹33,891–₹34,115 → ₹33,196–₹33,381 | ₹32,218–₹32,324 → ₹31,513–₹31,650 |
| Low growth and high inflation | ₹60,549–₹64,460 → ₹59,970–₹63,660 | ₹61,663–₹63,224 → ₹60,958–₹62,429 | ₹61,594–₹62,366 → ₹60,847–₹61,574 |
| Early 30% equity shock | ₹41,093–₹41,742 → ₹40,379–₹40,917 | ₹40,598–₹40,847 → ₹39,776–₹39,982 | ₹40,332–₹40,453 → ₹39,468–₹39,568 |
| Late 30% equity shock | ₹44,666–₹45,729 → ₹44,120–₹44,771 | ₹48,186–₹48,446 → ₹47,089–₹47,303 | ₹49,817–₹49,953 → ₹48,593–₹48,705 |
| Joint shock | ₹42,570–₹46,148 → ₹41,789–₹45,152 | ₹42,683–₹44,095 → ₹41,740–₹43,062 | ₹42,427–₹43,125 → ₹41,423–₹42,076 |
| Higher costs, modeled tax and SBI cash-release lag | ₹37,796–₹39,114 → ₹37,138–₹38,337 | ₹34,616–₹34,979 → ₹33,906–₹34,228 | ₹32,909–₹33,082 → ₹32,189–₹32,342 |

The December reference requires ₹6,513–₹6,650 above the original starting SIP for growth, ₹8,196–₹8,381 for diversified, and ₹11,706–₹12,214 for defensive. In the late equity shock, defensive has the lowest break-even SIP across every matched sovereign route and a December modeled drawdown of 11.62–15.96% at the original SIP. The corresponding December drawdown for growth is 24.52–24.63%. The low-growth/high-inflation case requires ₹59,970–₹63,660 across all three December allocations.

## What two more months change at the original ₹25,000 SIP

| Allocation | October reference real wealth | December reference real wealth | Change from waiting with 120 payments | Combined change with 122 payments |
| --- | ---: | ---: | ---: | ---: |
| Defensive | ₹72.70–₹73.38 lakh | ₹73.38–₹73.96 lakh | −₹0.15 to −₹0.05 lakh | +₹0.57 to +₹0.67 lakh |
| Diversified | ₹77.37–₹77.64 lakh | ₹78.14–₹78.37 lakh | +₹0.01 to +₹0.05 lakh | +₹0.73 to +₹0.77 lakh |
| Growth | ₹79.66–₹79.79 lakh | ₹80.48–₹80.60 lakh | +₹0.08 to +₹0.10 lakh | +₹0.80 to +₹0.82 lakh |

In the reference cases, two additional payments contribute about ₹0.72 lakh in real terminal value. The best December reference case still falls ₹9.40 lakh short of the floor. In the low-growth/high-inflation case, waiting without additional payments reduces real terminal wealth by ₹0.38–₹0.49 lakh, and two more payments bring the total change to +₹0.10–₹0.21 lakh. The difference depends on the assumed price path, annual tax and cash release.

## Funding, exit and tax conventions

- ₹42 lakh upfront and 10% SIP increases after each 12 payments stay fixed. The starting SIP varies for the break-even calculation. The base uses ₹25,000 and 120 or 122 month-end payments. The scenario sells in time for assumed proceeds release at the selected endpoint. All real values use the illustrative October 2026 base.
- For each pair at ₹25,000, replay December with the same 120 payments as October. The difference from October measures the change in the exit date with constant funding. The remaining difference to the standard 122-payment December result measures the two extra SIPs under that exit. Inflation and the realization timing of costs and tax are reflected in both effects.
- Test the whole-rupee starting SIP against exact settled cash and the unrounded nominal value of ₹90 lakh real. Verify the preceding rupee falls below the target. These are adjacent crossings within a bounded search. Whole-lot purchases and tax thresholds can introduce discontinuities between tested levels. Realized returns and future tax rules remain uncertain.
- All product, personal tax and settlement inputs retain the research scope of WP2 and the original WP3 stress report. Modeled drawdown uses flow-adjusted month-end wealth at the original SIP. It includes modeled fee and tax events. Intramonth drawdown can be greater.

## Reproduce

```text
python decision/g6_3_wp3_exit_sip.py --check
python decision/audit_g6_3_wp3_exit_sip.py
```

The audit independently rebuilds the escalating funding sequence and reruns the dated ledger at each passing SIP and its predecessor. It verifies original stress anchors, exact dates, inflation and exit attribution. [Machine-readable results](results_v1.json)

Both SBI accrual cases remain in scope. The live direct-bond quote and paid Silver ETF history stay deferred, and RBI T-bill payment timing stays open. Statistical calibration and execution remain separate evidence gates. Investment authorization remains **NO-GO**.
