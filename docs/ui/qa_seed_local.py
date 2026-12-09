"""LOCAL QA SEED — development only. Never run against production.

Creates a demo account with paper-only history so the dashboard can be reviewed with
real records. Values are stored through the application's own models; the UI still
renders only what the API returns.

Usage:
    # in backend/, with the repo virtualenv
    python manage.py shell < docs/ui/qa_seed_local.py

Then set the password you want at the top before running. Delete the account afterwards:

    python manage.py shell -c "from django.contrib.auth.models import User; User.objects.filter(username='demo@sharemarket.local').delete()"
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.utils import timezone

from apps.catalog.models import Strategy
from apps.execution.models import OrderIntent, PaperOrder
from apps.instances.models import StrategyInstance
from apps.subscriptions.models import StrategyEntitlement, Subscription, SubscriptionPlan

EMAIL = "demo@sharemarket.local"
PASSWORD = "CHANGE_ME_BEFORE_RUNNING"

now = timezone.now()
strategies = {s.slug: s for s in Strategy.objects.all()}

user, _ = User.objects.get_or_create(username=EMAIL, defaults={"email": EMAIL})
user.email = EMAIL
user.is_staff = True
user.set_password(PASSWORD)
user.save()

plan, _ = SubscriptionPlan.objects.get_or_create(
    slug="workspace-pro",
    defaults={
        "name": "Workspace Pro",
        "description": "Both strategies in paper mode.",
        "duration_days": 30,
        "price": Decimal("1499.00"),
        "currency": "INR",
        "is_enabled": True,
    },
)
plan.strategies.set(list(strategies.values()))

Subscription.objects.filter(user=user, plan=plan).delete()
sub = Subscription.objects.create(
    user=user,
    plan=plan,
    status="ACTIVE",
    start_at=now - timedelta(days=10),
    expires_at=now + timedelta(days=20),
)
for slug in ("st-daily-touch", "index-avg"):
    strategy = strategies.get(slug)
    if strategy:
        StrategyEntitlement.objects.get_or_create(
            user=user,
            strategy=strategy,
            defaults={
                "subscription": sub,
                "status": "ACTIVE",
                "effective_from": sub.start_at,
                "effective_until": sub.expires_at,
            },
        )


def instance(slug, name):
    obj, _ = StrategyInstance.objects.get_or_create(
        user=user,
        name=name,
        defaults={
            "strategy": strategies[slug],
            "plugin_id": slug,
            "plugin_version": "1.0.0",
            "status": "RUNNING",
            "health": "OK",
            "execution_mode": "PAPER",
            "config": {},
        },
    )
    return obj


st = instance("st-daily-touch", "ST Primary")
ix = instance("index-avg", "Index NIFTY")

OrderIntent.objects.filter(user=user).delete()
counter = {"n": 0}


def order(target, slug, instrument, side, qty, price, intent_type, days_ago, hour):
    counter["n"] += 1
    stamp = (now - timedelta(days=days_ago)).replace(
        hour=hour, minute=(counter["n"] * 7) % 60, second=0, microsecond=0
    )
    intent = OrderIntent.objects.create(
        user=user,
        instance=target,
        strategy_slug=slug,
        instrument_id=instrument,
        instrument_type="EQ",
        side=side,
        quantity=Decimal(qty),
        order_type="MARKET",
        price=Decimal(price),
        intent_type=intent_type,
        execution_mode="PAPER",
        idempotency_key=f"qa:{slug}:{instrument}:{side}:{counter['n']}",
        status="EXECUTED",
        risk_result={"approved": True},
    )
    paper = PaperOrder.objects.create(
        intent=intent,
        user=user,
        instance=target,
        instrument_id=instrument,
        side=side,
        quantity=Decimal(qty),
        filled_quantity=Decimal(qty),
        price=Decimal(price),
        order_type="MARKET",
        status="FILLED",
        fill_model="immediate_full",
        mode="PAPER",
    )
    OrderIntent.objects.filter(pk=intent.pk).update(created_at=stamp)
    PaperOrder.objects.filter(pk=paper.pk).update(created_at=stamp)


ST_BOOKS = [
    ("NSE:RELIANCE", "2810.00", "2864.50"),
    ("NSE:INFY", "1604.00", "1642.00"),
    ("NSE:TCS", "3880.00", "3925.50"),
    ("NSE:HDFCBANK", "1688.00", "1712.40"),
    ("NSE:ICICIBANK", "1218.00", "1196.25"),
]
INDEX_BOOKS = [
    ("NFO:NIFTY24DEC24500CE", "178.40", "194.10"),
    ("NFO:NIFTY24DEC24600PE", "166.20", "172.90"),
    ("NFO:NIFTY24DEC24400CE", "142.60", "136.80"),
]

for index in range(12):
    buy_day = 28 - index * 2
    sell_day = buy_day - 1
    hour = 9 + (index % 6)
    if index % 3 == 2:
        instrument, buy, sell = INDEX_BOOKS[index % len(INDEX_BOOKS)]
        order(ix, "index-avg", instrument, "BUY", "75", buy, "ENTRY", buy_day, hour)
        order(ix, "index-avg", instrument, "SELL", "75", sell, "EXIT", sell_day, hour + 2)
    else:
        instrument, buy, sell = ST_BOOKS[index % len(ST_BOOKS)]
        order(st, "st-daily-touch", instrument, "BUY", "40", buy, "ENTRY", buy_day, hour)
        order(st, "st-daily-touch", instrument, "SELL", "40", sell, "EXIT", sell_day, hour + 1)

order(st, "st-daily-touch", "NSE:SBIN", "BUY", "80", "812.40", "ENTRY", 6, 10)
order(st, "st-daily-touch", "NSE:SBIN", "SELL", "40", "828.10", "PARTIAL_EXIT", 4, 13)
order(st, "st-daily-touch", "NSE:INFY", "BUY", "30", "1608.00", "ENTRY", 3, 9)
order(st, "st-daily-touch", "NSE:TCS", "BUY", "15", "3902.00", "ENTRY", 2, 11)
order(ix, "index-avg", "NFO:NIFTY24DEC24700CE", "BUY", "75", "158.75", "ENTRY", 1, 10)

print("QA seed complete:", EMAIL)
