"""Monthly report building and rendering (text/Markdown and JSON)."""
from __future__ import annotations

from collections import defaultdict

from .categorize import categorize_all, load_rules
from .detect import Alert, detect_all
from .parser import Transaction


def build_report(transactions: list[Transaction],
                 rules: dict | None = None) -> dict:
    categorize_all(transactions, rules if rules is not None else load_rules())
    months: dict[str, dict] = {}
    by_month: dict[str, list[Transaction]] = defaultdict(list)
    for tx in transactions:
        by_month[tx.date.strftime("%Y-%m")].append(tx)

    for month in sorted(by_month):
        txs = by_month[month]
        income = round(sum(t.amount for t in txs if t.amount > 0), 2)
        expenses = round(-sum(t.amount for t in txs if t.amount < 0), 2)
        categories: dict[str, float] = defaultdict(float)
        merchants: dict[str, float] = defaultdict(float)
        for tx in txs:
            if tx.amount < 0:
                categories[tx.category] += abs(tx.amount)
                merchants[tx.description] += abs(tx.amount)
        months[month] = {
            "income": income,
            "expenses": expenses,
            "net": round(income - expenses, 2),
            "transactions": len(txs),
            "top_categories": [
                {"category": c, "total": round(v, 2)}
                for c, v in sorted(categories.items(),
                                   key=lambda kv: -kv[1])[:5]],
            "top_merchants": [
                {"merchant": m, "total": round(v, 2)}
                for m, v in sorted(merchants.items(),
                                   key=lambda kv: -kv[1])[:5]],
        }
    alerts: list[Alert] = detect_all(transactions)
    return {
        "transactions": len(transactions),
        "period": ({"from": min(t.date for t in transactions).isoformat(),
                    "to": max(t.date for t in transactions).isoformat()}
                   if transactions else None),
        "months": months,
        "alerts": [a.to_dict() for a in alerts],
    }


def render_text(report: dict) -> str:
    lines = ["# Bank statement report", ""]
    if report["period"]:
        lines.append(f"Period: {report['period']['from']} to "
                     f"{report['period']['to']} "
                     f"({report['transactions']} transactions)")
        lines.append("")
    for month, data in report["months"].items():
        lines += [f"## {month}", "",
                  f"- Income:   {data['income']:>10.2f} EUR",
                  f"- Expenses: {data['expenses']:>10.2f} EUR",
                  f"- Net:      {data['net']:>10.2f} EUR", "",
                  "Top categories:"]
        lines += [f"  - {c['category']}: {c['total']:.2f} EUR"
                  for c in data["top_categories"]]
        lines += ["", "Top merchants:"]
        lines += [f"  - {m['merchant']}: {m['total']:.2f} EUR"
                  for m in data["top_merchants"]]
        lines.append("")
    lines.append(f"## Alerts ({len(report['alerts'])})")
    lines.append("")
    if report["alerts"]:
        lines += [f"- [{a['kind']}] {a['message']}"
                  for a in report["alerts"]]
    else:
        lines.append("- None")
    lines.append("")
    lines.append("_Generated locally from a CSV export. Demo/personal "
                 "project — not financial advice._")
    return "\n".join(lines)
