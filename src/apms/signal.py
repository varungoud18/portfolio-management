"""MarketSignalAgent: cuts equity exposure when equities are falling or turbulent.

Uses only prices up to the current day. It can lower the equity target, never raise it.
"""

from collections import deque
from statistics import fmean, pstdev

WINDOW = 40  # trading days
VOL_LIMIT = 0.25  # annualised
CUT_PERCENT = 50  # share of the equity target moved to government securities


class MarketSignalAgent:
    def __init__(self):
        self.returns = deque(maxlen=WINDOW)
        self.previous = None

    def observe(self, day):
        equities = [s for s, i in day.instruments.items() if i.asset_class == "equity"]
        if self.previous:
            self.returns.append(fmean(day.prices[s] / self.previous[s] - 1 for s in equities))
        self.previous = day.prices

    def risk_off(self):
        if len(self.returns) < WINDOW:
            return False
        return sum(self.returns) < 0 or pstdev(self.returns) * 252**0.5 > VOL_LIMIT

    def adjust(self, targets):
        if not self.risk_off():
            return targets
        cut = targets.get("equity", 0) * CUT_PERCENT // 100
        return {**targets, "equity": targets.get("equity", 0) - cut, "gsec": targets.get("gsec", 0) + cut}
