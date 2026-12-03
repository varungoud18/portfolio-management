"""Core types. All money is integer paise; all ratios are integer basis points."""

from dataclasses import dataclass, field

BPS = 10_000


@dataclass(frozen=True)
class Instrument:
    symbol: str
    asset_class: str  # "gsec", "corp" or "equity"
    issuer: str
    risk: int  # 1 (safest) to 5 (riskiest)


@dataclass(frozen=True)
class Mandate:
    """Hard limits for one client."""

    max_risk: int  # highest instrument risk the client may buy or hold
    max_equity_bps: int
    max_issuer_bps: int  # does not apply to government securities
    min_cash_bps: int
    banned_issuers: frozenset = frozenset()


@dataclass(frozen=True)
class Order:
    symbol: str
    qty: int  # positive buys, negative sells


@dataclass
class Account:
    client_id: str
    mandate: Mandate
    targets: dict  # asset class -> target weight in bps
    cash: int
    holdings: dict = field(default_factory=dict)  # symbol -> units

    def nav(self, prices):
        return self.cash + sum(q * prices[s] for s, q in self.holdings.items())


@dataclass(frozen=True)
class MarketDay:
    day: int
    prices: dict
    instruments: dict  # symbol -> Instrument, with ratings as of this day
    halted: frozenset = frozenset()


def fee(notional, cost_bps):
    """Transaction cost, rounded up so it is never understated."""
    return (notional * cost_bps + BPS - 1) // BPS
