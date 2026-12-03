# Problem 5: Autonomous Portfolio Management System

**Candidate Name:** Varun Goud Karupothula
**Institution & Roll Identifier:** Vellore Institute of Technology, Andhra Pradesh | 23BCE7216
**GitHub Repository Link:** https://github.com/varungoud18/portfolio-management
**Target Commit Hash:** supplied with the submission (a commit cannot contain its own hash)

## 1. Problem Definition
Manage 50 accounts with different suitability limits over 504 trading days with no non-compliant or unsuitable trade, despite crashes, downgrades and halts.

## 2. Solution Approach and Use Case
A wealth operations user:
1. Chooses a seed, client count and horizon.
2. Each client receives a conservative, moderate or aggressive mandate, some with banned issuers.
3. Daily, a risk agent sells whatever breaches a limit.
4. Weekly, a signal agent halves the equity target if the last 40 days fell or were volatile, and a rebalancing agent trades toward targets. A coordinator orders the agents and freezes buying while a breach cannot be cleared.
5. Every order passes one compliance gate.
6. The user receives breach counts, returns, drawdown, fees and a trade-log hash.

**Key decision:** agents are deterministic rules, not LLMs. This trades adaptive judgement for reproducibility and testability. Agents propose; only the gate can change an account.

## 3. User Interface
Command line, JSON output.

## 4. Architecture and Technical Approach
`market -> Coordinator (Risk, MarketSignal, Rebalance agents) -> compliance gate -> account -> audit`

**Formulation:** for each account, constrain instrument risk rating, banned issuers, equity weight, per-issuer weight (government securities exempt) and minimum cash.
- A buy is accepted only if the resulting portfolio satisfies every constraint.
- A sell is accepted if it creates no new violation, so de-risking is possible while already in breach.

**Numerics:** money is integer paise and limits are basis points. Weights are compared by cross-multiplication, so boundaries are exact. Fees round up.

**Structures:** dictionaries; each check is linear in holdings. Standard-library Python suits this daily-frequency workload.

**Market:** seeded random returns with a common equity/credit factor, crashes, downgrades and halts of 1 to 5 days.

## 5. Invariants and Edge Conditions
Guaranteed by the gate:
- No executed trade creates a new breach.
- No short positions or negative cash.
- No trade in a halted instrument.
- The same seed gives an identical trade log.

**Not guaranteed:** price moves and downgrades cause passive breaches. These are corrected when trading allows.

Execution is single-threaded.

**Tests:** exact cap boundary, rounding, invalid orders, random orders under stress, unseen seeds, stressed market, determinism, zero rejected agent orders across 100 seeds, and signal direction.

## 6. Benchmarks
Environment: Intel x86-64 (family 6, model 140), Windows 11, Python 3.11.5. Assumptions: Rs 1 crore per client, 10 bps cost, fills at the day's close.

| Measure | Result |
|---|---|
| 50 clients, 504 days | 0.59 s |
| 500 clients, 504 days | 5.66 s |
| Gate latency p50 / p99 (500 clients) | 5.5 / 15.3 µs |

| Mean over seeds 0-99 | Signal on | Signal off |
|---|---|---|
| Median two-year return | 6.27% | 5.90% |
| Worst client return | -2.29% | -4.95% |
| Maximum drawdown | 14.64% | 19.30% |
| Sharpe (risk-free 6.5%) | -1.02 | -1.08 |
| Fees per run (Rs) | 27.8 lakh | 8.2 lakh |

In both modes: 0 trade-created breaches, 0 rejected orders, and 79 account-days ending in breach, all while holding a halted instrument.

**Reading the results:** the signal cuts drawdown, barely changes Sharpe and triples fees. Sharpe is negative because the simulated crashes cost about as much as the equity drift earns, so risk is not rewarded in this market. Not evidence of real performance.

## 7. Trade-offs and Scalability
- All-or-nothing checks are simple but never resize a rejected order.
- Recomputing violations favours correctness over speed.
- "Halt-explained" is coarse: any held halted instrument counts.
- Not modelled: liquidity, market impact, taxes, coupons, settlement.

**At 10x scale** (500 clients) a run takes about 6 s; the single Python loop is the bottleneck. Accounts are independent, so shard them across processes, merge trade logs in client order to stay deterministic, and cache position values.

## 8. AI Assistance Audit Log
**Tool:** Claude Code (Claude Sonnet 5.5): analysis, code, tests, draft.

**Flaw 1:** the AI-written rebalancing agent sized buys from target gaps without checking available cash. Small sells inside the tolerance band were skipped, so buys overspent.

**Diagnosis:** counting rejection reasons on seed 42 showed all 315 rejections were buys failing on cash (216 minimum cash, 99 insufficient cash). The gate blocked them, so no breach occurred.

**Fix:** buys are now clipped to cash remaining after sells, fees and a reserve. Seed 42 rejections fell to 0, with a regression test added.

**Flaw 2:** AI-written agents proposed buys for accounts stuck holding a halted, unsuitable instrument (17 rejections over 100 seeds). The coordinator now freezes buys there.
