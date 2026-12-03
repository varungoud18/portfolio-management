"""Agents only propose orders. They cannot mutate accounts.

RiskAgent    sells whatever is causing a breach.
RebalanceAgent moves the portfolio toward its targets, inside a safety buffer.
"""

from .compliance import violations
from .domain import BPS, Order, fee


class RiskAgent:
    def __init__(self, buffer_bps):
        self.buffer = buffer_bps

    def propose(self, account, day):
        m = account.mandate
        nav = account.nav(day.prices)
        found = violations(m, account.cash, account.holdings, day)
        sells = {}

        def trim(symbols, excess):
            for s in sorted(symbols):
                if excess <= 0:
                    return
                if s in day.halted:
                    continue
                price = day.prices[s]
                free = account.holdings[s] - sells.get(s, 0)
                qty = min(free, -(-excess // price))
                if qty > 0:
                    sells[s] = sells.get(s, 0) + qty
                    excess -= qty * price

        held = account.holdings
        for rule, subject in sorted(found):
            if rule in ("suitability", "banned_issuer"):
                sells[subject] = held[subject]  # full exit
        for rule, subject in sorted(found):
            if rule == "equity_cap":
                group = [s for s in held if day.instruments[s].asset_class == "equity"]
                cap = m.max_equity_bps
            elif rule == "issuer_cap":
                group = [
                    s for s in held
                    if day.instruments[s].issuer == subject
                    and day.instruments[s].asset_class != "gsec"
                ]
                cap = m.max_issuer_bps
            elif rule == "min_cash":
                need = (m.min_cash_bps + self.buffer) * nav // BPS - account.cash
                trim(held, need)
                continue
            else:
                continue
            value = sum((held[s] - sells.get(s, 0)) * day.prices[s] for s in group)
            trim(group, value - (cap - self.buffer) * nav // BPS)
        return [Order(s, -q) for s, q in sorted(sells.items()) if s not in day.halted]


class RebalanceAgent:
    def __init__(self, buffer_bps, band_bps, cost_bps):
        self.buffer = buffer_bps
        self.band = band_bps
        self.cost = cost_bps

    def target_values(self, account, day, class_targets):
        """Split each class target equally over eligible names, respecting caps."""
        m = account.mandate
        nav = account.nav(day.prices)
        targets = {}
        issuer_room = {}
        for asset_class, weight in sorted(class_targets.items()):
            if asset_class == "equity":
                weight = min(weight, m.max_equity_bps - self.buffer)
            names = [
                s for s, i in sorted(day.instruments.items())
                if i.asset_class == asset_class
                and i.risk <= m.max_risk
                and i.issuer not in m.banned_issuers
                and s not in day.halted
            ]
            if not names:
                continue  # nothing suitable: the money stays in cash
            share = max(weight, 0) * nav // BPS // len(names)
            for s in names:
                value = share
                if asset_class != "gsec":
                    issuer = day.instruments[s].issuer
                    room = issuer_room.setdefault(
                        issuer, max(m.max_issuer_bps - self.buffer, 0) * nav // BPS
                    )
                    value = min(share, room)
                    issuer_room[issuer] = room - value
                targets[s] = value
        return targets

    def propose(self, account, day, class_targets=None):
        nav = account.nav(day.prices)
        targets = self.target_values(account, day, class_targets or account.targets)
        orders = []
        for s in sorted(set(targets) | set(account.holdings)):
            if s in day.halted:
                continue
            price = day.prices[s]
            gap = targets.get(s, 0) - account.holdings.get(s, 0) * price
            if abs(gap) * BPS < self.band * nav:
                continue
            qty = abs(gap) // price
            if qty:
                orders.append(Order(s, qty if gap > 0 else -qty))
        # Sells first, so that they fund the buys.
        orders.sort(key=lambda o: (o.qty > 0, o.symbol))
        return self.fit_to_cash(account, day, orders)

    def fit_to_cash(self, account, day, orders):
        """Shrink buys so that they never spend the cash reserve."""
        reserve = (account.mandate.min_cash_bps + self.buffer) * account.nav(day.prices) // BPS
        budget = account.cash - reserve
        fitted = []
        for order in orders:
            price = day.prices[order.symbol]
            qty = order.qty
            if qty > 0:
                unit = price + fee(price, self.cost)  # conservative per-unit cost
                qty = min(qty, max(budget, 0) // unit)
                budget -= qty * unit
            else:
                budget += -qty * price - fee(-qty * price, self.cost)
            if qty:
                fitted.append(Order(order.symbol, qty))
        return fitted
