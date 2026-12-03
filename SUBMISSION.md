# Problem 5: Autonomous Portfolio Management System

**Candidate Name:** Varun Goud Karupothula
**Institution & Roll Identifier:** Vellore Institute of Technology, Andhra Pradesh | 23BCE7216
**GitHub Repository Link:** https://github.com/varungoud18/portfolio-management
**Target Commit Hash:** TODO

## 1. Problem Definition
Manage 50 client accounts with different suitability limits over two simulated years (504 trading days), without any trade that is non-compliant or unsuitable, including when markets crash, ratings fall or instruments stop trading.

## 2. Solution Approach and Use Case
A wealth operations user:
1. Chooses a seed, client count and horizon.
2. Each client receives a conservative, moderate or aggressive mandate, some with banned issuers.
3. Daily, a risk agent sells whatever breaches a limit.
4. Weekly, a rebalancing agent moves accounts toward target allocations.
5. Every order passes one compliance gate.
6. The user receives breach counts, returns, drawdown, fees and a trade-log hash.

**Key decision:** agents are deterministic rules, not LLMs. This gives up adaptive judgement for reproducibility, explainability and testability. Agents propose; only the gate can change an account.

## 3. User Interface
Command line input, JSON output. No graphical interface.

## 4. Architecture and Technical Approach
`market -> RiskAgent / RebalanceAgent -> compliance gate -> account -> audit`

**Formulation:** for each account, constrain instrument risk rating, banned issuers, equity weight, per-issuer weight (government securities exempt) and minimum cash.
- A buy is accepted only if the resulting portfolio satisfies every constraint.
- A sell is accepted if it creates no new violation, so de-risking is possible while already in breach.

**Numerics:** money is integer paise and limits are basis points. Weights are compared by cross-multiplication, so boundaries are exact. Fees round up.

**Structures:** dictionaries of holdings and prices; each check is linear in holdings. Runtime uses only the Python standard library, which suits a small, daily-frequency workload.

**Market:** seeded random returns with a common equity/credit factor, crashes, downgrades and halts of 1 to 5 days.

## 5. Invariants and Edge Conditions
Guaranteed by the gate:
- No executed trade creates a new breach.
- No short positions or negative cash.
- No trade in a halted instrument.
- The same seed gives an identical trade log.

**Not guaranteed:** price moves and downgrades cause passive breaches. These are corrected when trading allows.

Execution is single-threaded and accounts are independent.

**Tests:** exact cap boundary, fee rounding, invalid orders leaving state unchanged, over 1,000 random executed orders under stress, six unseen seeds, a stressed market, determinism, and unaffordable buys.

## 6. Benchmarks
Environment: Intel x86-64 (family 6, model 140), Windows 11, Python 3.11.5. Assumptions: Rs 1 crore per client, 10 bps cost, fills at the day's close.

| Measure | Result |
|---|---|
| 50 clients, 504 days | 0.28 s |
| 500 clients, 504 days | 2.64 s |
| Gate latency p50 / p99 (500 clients) | 5.2 / 12.7 µs |
| Seed 42 trades / rejections | 1,654 / 0 |
| Passive breach account-days | 88 |
| Median / worst two-year return | 9.13% / -14.00% |
| Maximum drawdown | 26.75% |

Across seeds 0 to 99: 0 trade-created breaches, 17 rejected orders, and 79 account-days ending in breach, all on days when the account held a halted instrument. Returns come from synthetic data and are not evidence of investment performance.

## 7. Trade-offs and Scalability
- All-or-nothing order checks are simple but do not resize a rejected order.
- Equal weighting within an asset class is explainable but not optimised.
- Recomputing violations from scratch favours correctness over speed.
- The "halt-explained" metric is coarse: any held halted instrument counts.
- Not modelled: liquidity limits, market impact, taxes, coupons, settlement delay.

**At 10x scale** (500 clients) the run stays under 3 s. The single Python loop would become the limit at much larger scale. Since accounts are independent, shard them across processes, merge trade logs in client order to keep determinism, and cache position values incrementally.

## 8. AI Assistance Audit Log
**Tool:** Claude Code (Claude Sonnet 5.5), used for problem analysis, code, tests and this draft.

**Flaw found:** the AI-written rebalancing agent sized buys from target gaps without checking available cash. Small sells inside the tolerance band were skipped, so buys overspent.

**Diagnosis:** counting rejection reasons on seed 42 showed all 315 rejections were buys failing on cash (216 minimum cash, 99 insufficient cash). The gate blocked them, so no breach occurred.

**Fix:** buys are now clipped to cash remaining after sells, fees and a reserve. Seed 42 rejections fell to 0, with a regression test added.
