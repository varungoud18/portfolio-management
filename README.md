# Autonomous Portfolio Management (Problem 5)

50 client accounts, 504 trading days, synthetic market.

## Run

    docker build -t apms . && docker run --rm apms

Without Docker (Python 3.11+):

    pip install -r requirements-dev.txt
    python -m pytest -q
    PYTHONPATH=src python -m apms --seed 42      # PowerShell: $env:PYTHONPATH="src"
    PYTHONPATH=src python -m apms --no-signal    # comparison without the signal agent

## Flow

    market -> Coordinator: RiskAgent, MarketSignalAgent, RebalanceAgent (propose)
           -> compliance gate -> account -> audit

## Guarantees and limits

- No executed trade creates a breach. Buys must leave the account fully compliant.
- Price moves and downgrades can still cause *passive* breaches. They are detected
  and corrected the same day, except where a trading halt prevents it.
- Assumptions: synthetic prices, fills at the same day's close, unlimited liquidity,
  no taxes, coupons or market impact.
