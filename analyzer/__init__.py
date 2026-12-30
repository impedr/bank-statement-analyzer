"""Bank statement analyzer — local CSV analysis with alerts.

Personal/portfolio project by Pedro Silva. CSV import only: no bank
login, no credentials, no data leaves the machine.
"""
from .parser import Transaction, parse_statement_file, parse_statement_text
from .report import build_report, render_text

__all__ = ["Transaction", "parse_statement_file", "parse_statement_text",
           "build_report", "render_text"]
__version__ = "1.0.0"
