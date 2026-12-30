"""Flexible bank-statement CSV parsing (standard library only).

Handles the formats Portuguese and international banks commonly export:
- ';' or ',' delimiters (auto-detected)
- PT/EN headers (Data/Date, Descrição/Description, Montante/Amount,
  Débito/Crédito, Saldo/Balance, ...)
- European numbers (1.234,56 / -45,90) and ISO numbers (1234.56)
- Dates as DD/MM/YYYY, YYYY-MM-DD or DD-MM-YYYY
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


@dataclass
class Transaction:
    date: date
    description: str
    amount: float  # signed: income positive, expense negative
    balance: float | None = None
    category: str = "other"
    raw: dict = field(default_factory=dict, repr=False)


def _normalize_header(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


_HEADER_ALIASES = {
    "date": {"data", "date", "data valor", "data movimento", "data operacao",
             "booking date", "value date", "transaction date"},
    "description": {"descricao", "description", "descritivo", "movimento",
                    "detalhe", "details", "concepto", "narrative", "memo"},
    "amount": {"montante", "amount", "valor", "importancia", "value",
               "montante eur", "amount eur"},
    "debit": {"debito", "debit", "saida", "withdrawal", "debits"},
    "credit": {"credito", "credit", "entrada", "deposit", "credits"},
    "balance": {"saldo", "balance", "saldo contabilistico", "running balance"},
}

_DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y",
                 "%Y/%m/%d", "%d.%m.%Y", "%m/%d/%Y")


def parse_number(value) -> float | None:
    """Parse European or ISO formatted numbers. Returns None if empty."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text or text in {"-", "--"}:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    text = re.sub(r"(?i)\b(eur|usd|gbp)\b", "", text)
    text = text.replace("€", "").replace("$", "").replace("\u00a0", " ")
    text = text.replace(" ", "").strip()
    if text.endswith("-"):
        negative, text = True, text[:-1]
    if text.startswith("+"):
        text = text[1:]
    if not re.fullmatch(r"-?[\d.,]+", text):
        return None
    if "," in text and "." in text:
        # The last separator is the decimal separator.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    elif "." in text:
        parts = text.lstrip("-").split(".")
        # 1.234 or 1.234.567 -> thousands separators, no decimals.
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3
                              and len(parts[0]) <= 3):
            text = text.replace(".", "")
    try:
        number = float(text)
    except ValueError:
        return None
    return -abs(number) if negative else number


def parse_date(value) -> date | None:
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    text = text.split()[0]  # drop any time component
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _detect_delimiter(sample: str) -> str:
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    counts = {d: first_line.count(d) for d in (";", ",", "\t", "|")}
    best = max(counts, key=counts.get)
    if counts[best] > 0:
        return best
    try:
        return csv.Sniffer().sniff(sample[:4096], delimiters=";,\t|").delimiter
    except csv.Error:
        return ";"


def _map_headers(fieldnames) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for name in fieldnames or []:
        normalized = _normalize_header(name)
        for key, aliases in _HEADER_ALIASES.items():
            if normalized in aliases and key not in mapping:
                mapping[key] = name
    return mapping


def parse_statement_text(text: str) -> list[Transaction]:
    """Parse CSV text into transactions, skipping unusable rows."""
    text = text.lstrip("\ufeff").strip()
    if not text:
        return []
    delimiter = _detect_delimiter(text)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    columns = _map_headers(reader.fieldnames)
    if "date" not in columns or "description" not in columns:
        raise ValueError(
            "Could not find date/description columns. Headers seen: "
            f"{reader.fieldnames}")
    if "amount" not in columns and not ({"debit", "credit"} & set(columns)):
        raise ValueError(
            "Could not find an amount (or debit/credit) column. "
            f"Headers seen: {reader.fieldnames}")

    transactions: list[Transaction] = []
    for row in reader:
        tx_date = parse_date(row.get(columns["date"]))
        description = (row.get(columns["description"]) or "").strip()
        if tx_date is None or not description:
            continue
        if "amount" in columns:
            amount = parse_number(row.get(columns["amount"]))
        else:
            debit = parse_number(row.get(columns.get("debit", ""))) or 0.0
            credit = parse_number(row.get(columns.get("credit", ""))) or 0.0
            amount = abs(credit) - abs(debit)
        if amount is None:
            continue
        balance = (parse_number(row.get(columns["balance"]))
                   if "balance" in columns else None)
        transactions.append(Transaction(
            date=tx_date, description=description, amount=round(amount, 2),
            balance=balance, raw=dict(row)))
    transactions.sort(key=lambda t: t.date)
    return transactions


def parse_statement_file(path: str | Path) -> list[Transaction]:
    path = Path(path)
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return parse_statement_text(path.read_text(encoding=encoding))
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {path}")
