"""Seeded synthetic market with crashes, downgrades and trading halts."""

import random

from .domain import Instrument, MarketDay

UNIVERSE = [
    Instrument("GSEC5", "gsec", "GOI", 1),
    Instrument("GSEC10", "gsec", "GOI", 1),
    Instrument("CORP_A", "corp", "AlphaFin", 2),
    Instrument("CORP_B", "corp", "BetaInfra", 2),
    Instrument("CORP_C", "corp", "GammaHousing", 3),
    Instrument("CORP_D", "corp", "DeltaPower", 3),
    Instrument("CORP_E", "corp", "EpsilonNBFC", 4),
    Instrument("EQ_LARGE", "equity", "IndexAMC", 3),
    Instrument("EQ_BANK", "equity", "BankAMC", 4),
    Instrument("EQ_MID", "equity", "MidAMC", 4),
    Instrument("EQ_SMALL", "equity", "SmallAMC", 5),
]

# asset class -> (annual drift, annual volatility, beta to the market shock)
DYNAMICS = {"gsec": (0.065, 0.04, 0.0), "corp": (0.085, 0.07, 0.2), "equity": (0.12, 0.20, 1.0)}


def generate(seed, days=504, downgrade_prob=0.004, halt_prob=0.002, crash_prob=0.006):
    rng = random.Random(seed)
    prices = {i.symbol: 100_000 for i in UNIVERSE}
    instruments = {i.symbol: i for i in UNIVERSE}
    halts = {}  # symbol -> days remaining
    for day in range(days):
        shock = -rng.uniform(0.05, 0.12) if rng.random() < crash_prob else 0.0
        market = rng.gauss(0, 1)
        halts = {s: n - 1 for s, n in halts.items() if n > 1}
        for symbol, inst in list(instruments.items()):
            drift, vol, beta = DYNAMICS[inst.asset_class]
            if symbol not in halts and rng.random() < halt_prob:
                halts[symbol] = rng.randint(1, 5)
            z = 0.7 * beta * market + rng.gauss(0, 1) * (1 - 0.49 * beta * beta) ** 0.5
            ret = drift / 252 + vol / 252**0.5 * z + beta * shock
            if inst.asset_class != "gsec" and inst.risk < 5 and rng.random() < downgrade_prob:
                instruments[symbol] = Instrument(symbol, inst.asset_class, inst.issuer, inst.risk + 1)
                ret -= 0.03
            if symbol not in halts:  # a halted instrument keeps its last price
                prices[symbol] = max(100, round(prices[symbol] * (1 + ret)))
        yield MarketDay(day, dict(prices), dict(instruments), frozenset(halts))
