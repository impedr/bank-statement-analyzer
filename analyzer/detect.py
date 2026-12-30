"""Alert detection: duplicates, subscription price rises, outliers,
negative-balance days. Pure functions over categorized transactions."""
from __future__ import annotations

import re
import statistics
from collections import defaultdict
from dataclasses import dataclass

from .categorize import normalize_text
from .parser import Transaction


@dataclass
class Alert:
    kind: str
    message: str
    date: str | None = None

    def to_dict(self) -> dict:
        return {"kind": self.kind, "message": self.message,
                "date": self.date}


def _merchant_key(description: str) -> str:
    text = normalize_text(description)
    text = re.sub(r"\d+", "", text)          # drop references/dates
    text = re.sub(r"[^a-z ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _similar(a: str, b: str) -> bool:
    if a == b:
        return True
    tokens_a, tokens_b = set(a.split()), set(b.split())
    if not tokens_a or not tokens_b:
        return False
    overlap = len(tokens_a & tokens_b) / max(len(tokens_a), len(tokens_b))
    return overlap >= 0.8


def detect_duplicates(transactions: list[Transaction],
                      window_days: int = 3) -> list[Alert]:
    alerts: list[Alert] = []
    expenses = [t for t in transactions if t.amount < 0]
    for i, tx in enumerate(expenses):
        for earlier in expenses[:i]:
            if abs(tx.amount - earlier.amount) > 0.005:
                continue
            if not (0 <= (tx.date - earlier.date).days <= window_days):
                continue
            if _similar(_merchant_key(tx.description),
                        _merchant_key(earlier.description)):
                alerts.append(Alert(
                    kind="duplicate_charge",
                    message=(f"Possible duplicate charge: "
                             f"{tx.description} {tx.amount:.2f} EUR on "
                             f"{earlier.date.isoformat()} and again on "
                             f"{tx.date.isoformat()}."),
                    date=tx.date.isoformat()))
                break
    return alerts


def detect_subscription_changes(transactions: list[Transaction]
                                ) -> list[Alert]:
    """Recurring subscriptions whose price rose vs the previous month."""
    by_merchant: dict[str, dict[str, float]] = defaultdict(dict)
    for tx in transactions:
        if tx.category == "subscriptions" and tx.amount < 0:
            month = tx.date.strftime("%Y-%m")
            key = _merchant_key(tx.description)
            # Keep the largest charge that month (the subscription itself).
            by_merchant[key][month] = max(
                by_merchant[key].get(month, 0.0), abs(tx.amount))
    alerts: list[Alert] = []
    for merchant, months in sorted(by_merchant.items()):
        ordered = sorted(months.items())
        for (prev_month, prev), (month, current) in zip(ordered,
                                                        ordered[1:]):
            if current - prev >= 0.50 and current > prev * 1.01:
                alerts.append(Alert(
                    kind="subscription_price_increase",
                    message=(f"Subscription price increase: {merchant} went "
                             f"from {prev:.2f} EUR ({prev_month}) to "
                             f"{current:.2f} EUR ({month})."),
                    date=f"{month}-01"))
    return alerts


def detect_large_expenses(transactions: list[Transaction]) -> list[Alert]:
    by_category: dict[str, list[float]] = defaultdict(list)
    for tx in transactions:
        if tx.amount < 0:
            by_category[tx.category].append(abs(tx.amount))
    medians = {cat: statistics.median(values)
               for cat, values in by_category.items() if len(values) >= 4}
    alerts: list[Alert] = []
    for tx in transactions:
        if tx.amount >= 0 or tx.category not in medians:
            continue
        median = medians[tx.category]
        if abs(tx.amount) > max(3 * median, median + 100) \
                and abs(tx.amount) > 100:
            alerts.append(Alert(
                kind="unusually_large_expense",
                message=(f"Unusually large {tx.category} expense: "
                         f"{tx.description} {tx.amount:.2f} EUR on "
                         f"{tx.date.isoformat()} (category median "
                         f"{median:.2f} EUR)."),
                date=tx.date.isoformat()))
    return alerts


def detect_negative_balance(transactions: list[Transaction]) -> list[Alert]:
    alerts: list[Alert] = []
    seen_days: set[str] = set()
    for tx in transactions:
        if tx.balance is not None and tx.balance < 0:
            day = tx.date.isoformat()
            if day not in seen_days:
                seen_days.add(day)
                alerts.append(Alert(
                    kind="negative_balance",
                    message=(f"Negative balance on {day}: "
                             f"{tx.balance:.2f} EUR."),
                    date=day))
    return alerts


def detect_all(transactions: list[Transaction]) -> list[Alert]:
    alerts = (detect_duplicates(transactions)
              + detect_subscription_changes(transactions)
              + detect_large_expenses(transactions)
              + detect_negative_balance(transactions))
    return sorted(alerts, key=lambda a: (a.date or "", a.kind))
