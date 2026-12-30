"""Command-line interface: python -m analyzer <statement.csv> [--json]"""
from __future__ import annotations

import argparse
import json
import sys

from .categorize import load_rules
from .parser import parse_statement_file
from .report import build_report, render_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="analyzer",
        description="Analyze a bank statement CSV locally: monthly "
                    "totals, categories and alerts. No bank login, "
                    "no data leaves your machine.")
    parser.add_argument("csv_file", help="Path to the statement CSV")
    parser.add_argument("--json", action="store_true",
                        help="Output the report as JSON")
    parser.add_argument("--config", default=None,
                        help="Path to a categories JSON rules file")
    args = parser.parse_args(argv)

    try:
        transactions = parse_statement_file(args.csv_file)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not transactions:
        print("No transactions found in that file.", file=sys.stderr)
        return 1
    report = build_report(transactions, load_rules(args.config))
    print(json.dumps(report, indent=2, ensure_ascii=False)
          if args.json else render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
