"""Keyword-based transaction categorization with editable rules."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .parser import Transaction

DEFAULT_RULES: dict[str, list[str]] = {
    "salary": ["vencimento", "salario", "ordenado", "salary", "payroll"],
    "rent_housing": ["renda", "aluguer", "rent", "condominio", "hipoteca"],
    "subscriptions": ["streaming", "subscricao", "subscription", "netflix",
                      "spotify", "youtube premium", "icloud", "google one",
                      "gym", "ginasio"],
    "utilities": ["eletricidade", "electricidade", "agua", "gas natural",
                  "internet", "fibra", "telemovel", "telefone", "energia"],
    "groceries": ["supermercado", "hipermercado", "mercearia", "groceries",
                  "supermarket", "talho", "padaria"],
    "transport": ["combustivel", "gasolina", "gasoleo", "portagem",
                  "estacionamento", "metro", "autocarro", "comboio",
                  "uber", "bolt", "fuel", "parking"],
    "dining": ["restaurante", "cafe", "pastelaria", "pizzaria", "takeaway",
               "restaurant", "coffee"],
    "health": ["farmacia", "clinica", "hospital", "dentista", "pharmacy"],
    "fees": ["comissao", "manutencao conta", "imposto selo", "juros", "fee"],
    "transfers": ["transferencia", "mb way", "mbway", "transfer", "pix"],
}


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", value.lower()).strip()


def load_rules(path: str | Path | None = None) -> dict[str, list[str]]:
    """Load rules from JSON if given/found, else use the built-in defaults."""
    candidates = []
    if path:
        candidates.append(Path(path))
    candidates.append(Path(__file__).resolve().parent.parent
                      / "config" / "categories.json")
    for candidate in candidates:
        if candidate.is_file():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            return {k: [normalize_text(w) for w in v]
                    for k, v in data.items() if not k.startswith("_")}
    return {k: [normalize_text(w) for w in v]
            for k, v in DEFAULT_RULES.items()}


def categorize(tx: Transaction, rules: dict[str, list[str]]) -> str:
    text = normalize_text(tx.description)
    for category, keywords in rules.items():
        if any(keyword in text for keyword in keywords):
            # A positive "transfer" stays a transfer; other positive
            # amounts that match an expense keyword are refunds/income.
            if tx.amount > 0 and category not in {"salary", "transfers"}:
                return "income"
            return category
    return "income" if tx.amount > 0 else "other"


def categorize_all(transactions: list[Transaction],
                   rules: dict[str, list[str]] | None = None
                   ) -> list[Transaction]:
    rules = rules if rules is not None else load_rules()
    for tx in transactions:
        tx.category = categorize(tx, rules)
    return transactions
