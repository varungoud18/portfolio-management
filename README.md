# Autonomous Portfolio Management (Problem 5)

Manages 50 client accounts over 504 trading days on a synthetic market. Agents propose trades; a single compliance gate decides.

## Run

    docker build -t apms . && docker run --rm apms

This runs the tests, then the simulation.

Without Docker (Python 3.11+, bash):

    pip install -r requirements-dev.txt
    python -m pytest -q
    PYTHONPATH=src python -m apms --seed 42      # PowerShell: set $env:PYTHONPATH="src" first
    PYTHONPATH=src python -m apms --no-signal    # comparison without the signal agent

Options: `--seed`, `--clients`, `--days`, `--cost-bps`, `--no-signal`.

## Architecture

```mermaid
flowchart TD
    M[Market simulator] --> C[Coordinator]
    C --> R[RiskAgent]
    C --> S[MarketSignalAgent]
    S -->|adjusted targets| B[RebalanceAgent]
    R -->|sell orders| G{Compliance gate}
    B -->|buy and sell orders| G
    G -->|accepted| A[Account]
    G -->|rejected| X[Counted, no change]
    A --> U[End-of-day audit and report]
```

| Module (`src/apms/`) | Responsibility |
|---|---|
| `domain.py` | Instruments, mandates, accounts, orders, fees |
| `compliance.py` | Rules and the gate; its `execute` is how trades change an account |
| `agents.py` | `RiskAgent` clears breaches; `RebalanceAgent` trades toward targets |
| `signal.py` | Halves the equity target after a falling or volatile 40 days |
| `coordinator.py` | Orders the agents; freezes buying while a breach cannot be cleared |
| `market.py` | Seeded prices, crashes, downgrades and halts |
| `simulation.py` | Client generation, daily loop, audit and metrics |

## Client mandates

| Profile | Max instrument risk (1-5) | Max equity | Max per issuer | Min cash |
|---|---|---|---|---|
| Conservative | 2 | 15% | 15% | 5% |
| Moderate | 3 | 50% | 15% | 3% |
| Aggressive | 5 | 75% | 25% | 2% |

Government securities are exempt from the issuer limit. Some clients also ban specific issuers.

## Gate rules

- A **buy** is accepted only if the whole account is compliant afterwards.
- A **sell** is accepted if it creates no new breach, so an account in breach can still de-risk.
- Short sales, negative cash and trades in halted instruments are rejected.
- Money is integer paise and limits are basis points, so boundaries are exact.

## Reading the output

| Field | Meaning |
|---|---|
| `active_breaches` | Breaches created by a trade |
| `passive_breach_account_days` | Account-days starting in breach before trading |
| `unresolved_end_of_day` | Account-days still in breach after trading |
| `unresolved_without_halt` | Of those, accounts holding no halted instrument |
| `trade_log_sha256` | Identical for identical inputs on the same setup |

## Guarantees and limits

- No executed trade creates a new breach.
- Price moves and downgrades can still cause *passive* breaches. They are corrected
  when trading allows; a halt can prevent it.
- Synthetic data. Simulated crashes offset the equity drift, so Sharpe ratios are negative.
- Fills at the same day's close, unlimited liquidity, no taxes, coupons or market impact.
