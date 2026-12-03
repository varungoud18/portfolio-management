import random

import pytest

from apms import compliance
from apms.domain import Account, Mandate, Order, fee
from apms.market import generate
from apms.signal import WINDOW, MarketSignalAgent
from apms.simulation import Config, make_clients, run

MANDATE = Mandate(max_risk=3, max_equity_bps=5000, max_issuer_bps=2000, min_cash_bps=0)


def first_day():
    return next(generate(1, days=1, downgrade_prob=0, halt_prob=0, crash_prob=0))


def account(cash=100_000_000, mandate=MANDATE):
    return Account("T", mandate, {}, cash)


@pytest.mark.parametrize(
    "order",
    [Order("EQ_SMALL", 1), Order("GSEC5", -1), Order("GSEC5", 10**9), Order("NOPE", 1), Order("GSEC5", 0)],
)
def test_bad_orders_are_rejected_without_side_effects(order):
    a = account()
    assert compliance.execute(a, order, first_day(), 10) is not None
    assert (a.cash, a.holdings) == (100_000_000, {})


def test_issuer_cap_boundary_is_exact():
    day = first_day()
    price = day.prices["CORP_A"]
    a = account(cash=10 * price)  # NAV is ten units, so the 20% cap is two units
    assert compliance.check(a, Order("CORP_A", 2), day, 0) is None
    assert compliance.check(a, Order("CORP_A", 3), day, 0) is not None


def test_fee_rounds_up():
    assert fee(1, 10) == 1
    assert fee(0, 10) == 0


def test_random_adversarial_orders_never_create_a_breach():
    rng = random.Random(7)
    accounts = make_clients(Config(seed=7, clients=10))
    executed = 0
    for day in generate(7, days=200, downgrade_prob=0.02, halt_prob=0.05, crash_prob=0.05):
        for a in accounts:
            for _ in range(10):
                order = Order(rng.choice(list(day.prices)), rng.randint(-3000, 3000))
                before = compliance.violations(a.mandate, a.cash, a.holdings, day)
                if compliance.execute(a, order, day, 10) is None:
                    executed += 1
                    after = compliance.violations(a.mandate, a.cash, a.holdings, day)
                    assert after <= before
                    assert order.symbol not in day.halted
                    if order.qty > 0:
                        assert not after
                assert a.cash >= 0
                assert all(q > 0 for q in a.holdings.values())
    assert executed > 1000


@pytest.mark.parametrize("seed", [0, 1, 2, 3, 99, 2026])
def test_unseen_seeds_have_no_active_or_avoidable_breaches(seed):
    report = run(Config(seed=seed))
    assert report.trades > 0
    assert report.active_breaches == 0
    assert report.unresolved_tradable == 0


def test_stressed_market_has_no_active_breaches():
    market = generate(5, days=504, downgrade_prob=0.03, halt_prob=0.05, crash_prob=0.05)
    assert run(Config(seed=5), market).active_breaches == 0


@pytest.mark.parametrize("seed", range(100))
def test_agents_never_propose_orders_the_gate_rejects(seed):
    # Regression: unaffordable buys, and buys while stuck in a halted breach.
    assert run(Config(seed=seed)).rejected == 0


def test_same_seed_gives_identical_trade_log():
    assert run(Config(days=100)).digest == run(Config(days=100)).digest


def test_signal_only_ever_lowers_equity():
    targets = {"gsec": 3500, "corp": 2500, "equity": 3501}
    agent = MarketSignalAgent()
    assert agent.adjust(targets) == targets  # not enough history yet
    agent.returns.extend([-0.01] * WINDOW)
    cut = agent.adjust(targets)
    assert cut["equity"] < targets["equity"]
    assert sum(cut.values()) == sum(targets.values())
