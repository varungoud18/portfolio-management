"""The single gate every trade must pass. Integer arithmetic only: no tolerances."""

from .domain import BPS, fee


def violations(mandate, cash, holdings, day):
    """Return the set of (rule, subject) pairs broken by this portfolio state."""
    values = {s: q * day.prices[s] for s, q in holdings.items() if q}
    nav = cash + sum(values.values())
    found = set()
    equity = 0
    issuers = {}
    for symbol, value in values.items():
        inst = day.instruments[symbol]
        if inst.risk > mandate.max_risk:
            found.add(("suitability", symbol))
        if inst.issuer in mandate.banned_issuers:
            found.add(("banned_issuer", symbol))
        if inst.asset_class == "equity":
            equity += value
        if inst.asset_class != "gsec":
            issuers[inst.issuer] = issuers.get(inst.issuer, 0) + value
    if equity * BPS > mandate.max_equity_bps * nav:
        found.add(("equity_cap", "equity"))
    for issuer, value in issuers.items():
        if value * BPS > mandate.max_issuer_bps * nav:
            found.add(("issuer_cap", issuer))
    if cash < 0 or cash * BPS < mandate.min_cash_bps * nav:
        found.add(("min_cash", "cash"))
    return found


def apply(account, order, day, cost_bps):
    """Pure function: the (cash, holdings) that would result from an order."""
    notional = abs(order.qty) * day.prices[order.symbol]
    signed = order.qty * day.prices[order.symbol]
    holdings = dict(account.holdings)
    holdings[order.symbol] = holdings.get(order.symbol, 0) + order.qty
    if not holdings[order.symbol]:
        del holdings[order.symbol]
    return account.cash - signed - fee(notional, cost_bps), holdings


def check(account, order, day, cost_bps):
    """Return None if the order is allowed, otherwise the reason for rejection."""
    if order.qty == 0:
        return "empty order"
    if order.symbol not in day.prices:
        return "unknown instrument"
    if order.symbol in day.halted:
        return "halted"
    if account.holdings.get(order.symbol, 0) + order.qty < 0:
        return "short sale"
    cash, holdings = apply(account, order, day, cost_bps)
    if cash < 0:
        return "insufficient cash"
    after = violations(account.mandate, cash, holdings, day)
    if order.qty > 0:
        # A buy must leave the whole portfolio compliant.
        return f"would breach {sorted(after)}" if after else None
    # A sell may happen while already in breach, but must not create a new one.
    new = after - violations(account.mandate, account.cash, account.holdings, day)
    return f"would create {sorted(new)}" if new else None


def execute(account, order, day, cost_bps):
    """The only code path that mutates an account. Returns the rejection reason."""
    reason = check(account, order, day, cost_bps)
    if reason is None:
        account.cash, account.holdings = apply(account, order, day, cost_bps)
    return reason
