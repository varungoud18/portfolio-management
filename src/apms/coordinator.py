"""Decides which agent acts, and in what order. It proposes; the gate still decides."""

from .compliance import violations


class Coordinator:
    def __init__(self, risk, signal, rebalance, rebalance_every):
        self.risk = risk
        self.signal = signal  # may be None
        self.rebalance = rebalance
        self.rebalance_every = rebalance_every

    def observe(self, day):
        """Call once per market day, before any account is processed."""
        if self.signal:
            self.signal.observe(day)

    def run_account(self, account, day, submit):
        def breached():
            return violations(account.mandate, account.cash, account.holdings, day)

        if breached():
            for order in self.risk.propose(account, day):
                submit(account, order, day)
        if day.day % self.rebalance_every:
            return
        targets = self.signal.adjust(account.targets) if self.signal else account.targets
        # A breach that could not be cleared (a halt) freezes buying for this account.
        frozen = bool(breached())
        for order in self.rebalance.propose(account, day, targets):
            if not (frozen and order.qty > 0):
                submit(account, order, day)
