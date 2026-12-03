"""Daily loop: de-risk, rebalance, then audit every account independently."""

import hashlib
import random
from dataclasses import dataclass, field

from . import compliance
from .agents import RebalanceAgent, RiskAgent
from .domain import BPS, Account, Mandate, fee
from .market import generate

PROFILES = {
    # name: (max_risk, max_equity, max_issuer, min_cash, targets)
    "conservative": (2, 1500, 1500, 500, {"gsec": 6500, "corp": 2500, "equity": 0}),
    "moderate": (3, 5000, 1500, 300, {"gsec": 3500, "corp": 2500, "equity": 3500}),
    "aggressive": (5, 7500, 2500, 200, {"gsec": 1000, "corp": 2000, "equity": 6500}),
}
START_CASH = 1_000_000_000  # Rs 1 crore in paise


@dataclass(frozen=True)
class Config:
    seed: int = 42
    clients: int = 50
    days: int = 504
    cost_bps: int = 10
    buffer_bps: int = 150
    band_bps: int = 100
    rebalance_every: int = 5


@dataclass
class Report:
    trades: int = 0
    rejected: int = 0
    active_breaches: int = 0  # breaches created by a trade: must always be zero
    passive_detected: int = 0  # account-days where the market caused a breach
    unresolved_eod: int = 0  # account-days still in breach after trading
    unresolved_tradable: int = 0  # of those, ones not explained by a halt
    fees: int = 0
    final_navs: dict = field(default_factory=dict)
    max_drawdown: float = 0.0
    digest: str = ""


def make_clients(config):
    rng = random.Random(config.seed + 1)
    accounts = []
    for n in range(config.clients):
        name = rng.choice(sorted(PROFILES))
        risk, equity, issuer, cash, targets = PROFILES[name]
        banned = frozenset(
            [rng.choice(["AlphaFin", "BetaInfra", "BankAMC"])] if rng.random() < 0.2 else []
        )
        mandate = Mandate(risk, equity, issuer, cash, banned)
        accounts.append(Account(f"C{n:03d}", mandate, dict(targets), START_CASH))
    return accounts


def run(config=Config(), market=None):
    accounts = make_clients(config)
    risk = RiskAgent(config.buffer_bps)
    rebalance = RebalanceAgent(config.buffer_bps, config.band_bps, config.cost_bps)
    report = Report()
    digest = hashlib.sha256()
    peaks = {}
    if market is None:
        market = generate(config.seed, config.days)

    def submit(account, order, day):
        before = compliance.violations(account.mandate, account.cash, account.holdings, day)
        if compliance.execute(account, order, day, config.cost_bps):
            report.rejected += 1
            return
        after = compliance.violations(account.mandate, account.cash, account.holdings, day)
        report.active_breaches += len(after - before)
        report.trades += 1
        report.fees += fee(abs(order.qty) * day.prices[order.symbol], config.cost_bps)
        digest.update(f"{day.day},{account.client_id},{order.symbol},{order.qty};".encode())

    for day in market:
        for account in accounts:
            breached = compliance.violations(account.mandate, account.cash, account.holdings, day)
            if breached:
                report.passive_detected += 1
                for order in risk.propose(account, day):
                    submit(account, order, day)
            if day.day % config.rebalance_every == 0:
                for order in rebalance.propose(account, day):
                    submit(account, order, day)

            left = compliance.violations(account.mandate, account.cash, account.holdings, day)
            if left:
                report.unresolved_eod += 1
                if not day.halted & set(account.holdings):
                    report.unresolved_tradable += 1
            nav = account.nav(day.prices)
            peak = peaks[account.client_id] = max(nav, peaks.get(account.client_id, nav))
            report.max_drawdown = max(report.max_drawdown, (peak - nav) / peak)
            report.final_navs[account.client_id] = nav
    report.digest = digest.hexdigest()
    return report


def summary(report):
    returns = sorted((n - START_CASH) * BPS // START_CASH / 100 for n in report.final_navs.values())
    return {
        "trades": report.trades,
        "rejected_orders": report.rejected,
        "active_breaches": report.active_breaches,
        "passive_breach_account_days": report.passive_detected,
        "unresolved_end_of_day": report.unresolved_eod,
        "unresolved_without_halt": report.unresolved_tradable,
        "fees_rupees": report.fees // 100,
        "median_return_pct": returns[len(returns) // 2],
        "worst_return_pct": returns[0],
        "max_drawdown_pct": round(report.max_drawdown * 100, 2),
        "trade_log_sha256": report.digest,
    }
