# WP4 challenge of the frozen WP3 evidence

**28 November 2026 · Conditional shortlist audit · NO-GO**

Audit base is [PR #67 at `273d70a`](https://github.com/K49M43/testrepo/tree/273d70acef349b3d622a6e365e8b5a5768f84cfe). The original WP3 challenge checks, separate ledger reruns and independent shortlist aggregation address computational reproduction. A separately assigned reviewer has yet to sign off on the decision, and the investor has yet to confirm the personal inputs.

| Question challenged | Finding and disposition |
| --- | --- |
| Are October and December compared on identical scenarios? | Pass. Compare 72 pairs across the three funding policies, four sovereign routes and six scenarios. All 84 prior forward rows match their applicable exit anchors. The independent audit reruns both sides of all 144 SIP crossings with a separately calculated payment schedule. The base ₹25,000 SIP misses the floor in all 144 cases. |
| Does shortening or extending the exit explain all change? | The decomposition reconciles within ₹0.02 after displayed rounding. Under low growth and 8% inflation, extending to December with the same 120 payments reduces real value by ₹0.38–₹0.49 lakh. Extra funding offsets that loss. The December comparison cannot be interpreted as the effect of waiting alone. |
| Are the reported SIPs decision-grade funding requirements? | The exact nominal target was crossed at the reported whole rupee, and its predecessor failed in every rerun. A constructed nonmonotone example passes at a lower unsampled value despite a valid adjacent crossing later. The memo therefore reports scenario-specific adjacent crossings. It treats affordability and implementation as open. |
| Does the shortlist have a stable winner? | No single policy leads every objective. For December, diversified has the smallest maximum real shortfall to the best alternative in each matched case at ₹2.69 lakh. Growth is ₹3.80 lakh and defensive ₹7.11 lakh. Drop the late shock and this metric favors growth, whose maximum gap becomes ₹0.97 lakh against ₹2.45 lakh for diversified. Keep all three. |
| Does the smallest drawdown imply the strongest real floor? | Defensive has the smallest maximum December month-end drawdown at 15.96%. Growth has the highest minimum ending wealth among the named cases at ₹52.27 lakh, with a maximum drawdown of 24.63%. Minimum terminal wealth occurs in low growth and high inflation. Maximum drawdown occurs under the late equity shock. Joint liquidity and within-month losses could worsen these results. |
| Does the NAV evidence support a 2036 probability or a silver allocation? | The 85-interval core and 48-interval jointly matched SBI tape are shorter than the planned 120/122-month holding period. The 23 NAV replays are descriptive and overlapping. The silver trial raises both historical value and drawdown over its common tape. Silver stays in research while paid traded history is deferred. |
| Does a sovereign scenario establish a usable route? | SBI's accounting cases describe one fund. An AMC accrual reconciliation, realized tracking and cash release still matter. LIC carries rolling duration and exchange liquidity. The direct bond has contractual cashflows and a verified listing, while the live size-qualified price stays deferred. The T-bill gate stays open for cash availability and rollover. |
| Will the results transfer to the investor? | Exact contribution and exit dates, CPI base, tolerable interim loss, sustainable SIP, personal tax and execution costs remain open. The named tax and liquidity stresses are illustrative. A real decision needs a recomputation with verified inputs and a separate reviewer. |

The calculations used the protocol and result bytes pinned in the [decision summary](../../../decision/decision_summary.json). Four deliberate changes were rejected. They removed SBI's accrual-in-mark case, let the predecessor SIP pass, altered an anchored drawdown, and altered the exit attribution. The checked scenario counts, funding budgets, real and nominal ranges, and regret values reproduce independently of the WP3 reporting code.

## Reproduce

```text
python decision/audit_g6_3_wp3_allocation_stress.py
python decision/audit_g6_3_wp3_exit_sip.py
python decision/audit_g6_3_wp4_shortlist.py --check
```

[Investor decision memo](../../../decision/2036_DECISION_MEMO.md) · [G6.3 acceptance gates](https://github.com/K49M43/testrepo/issues/44)
