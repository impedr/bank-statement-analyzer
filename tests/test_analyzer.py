import unittest
from datetime import date
from pathlib import Path

from analyzer.categorize import categorize_all, load_rules
from analyzer.detect import (detect_duplicates,
                             detect_negative_balance,
                             detect_subscription_changes)
from analyzer.parser import (Transaction, parse_date, parse_number,
                             parse_statement_file, parse_statement_text)
from analyzer.report import build_report

SAMPLE = (Path(__file__).resolve().parent.parent
          / "sample_data" / "extrato_demo.csv")


class TestParseNumber(unittest.TestCase):
    def test_european_formats(self):
        self.assertEqual(parse_number("1.234,56"), 1234.56)
        self.assertEqual(parse_number("-45,90"), -45.90)
        self.assertEqual(parse_number("1.150,00"), 1150.00)
        self.assertEqual(parse_number("€ 29,99"), 29.99)

    def test_iso_formats(self):
        self.assertEqual(parse_number("1234.56"), 1234.56)
        self.assertEqual(parse_number("-45.90"), -45.90)

    def test_thousands_and_empty(self):
        self.assertEqual(parse_number("1.234"), 1234.0)
        self.assertIsNone(parse_number(""))
        self.assertIsNone(parse_number(None))


class TestParseDate(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(parse_date("03/10/2026"), date(2026, 10, 3))
        self.assertEqual(parse_date("2026-10-03"), date(2026, 10, 3))
        self.assertEqual(parse_date("03-10-2026"), date(2026, 10, 3))


class TestParseStatement(unittest.TestCase):
    def test_semicolon_pt_headers(self):
        text = ("Data;Descrição;Montante;Saldo\n"
                "01/10/2026;VENCIMENTO DEMO;1.150,00;1.950,00\n"
                "02/10/2026;RENDA DEMO;-650,00;1.300,00\n")
        txs = parse_statement_text(text)
        self.assertEqual(len(txs), 2)
        self.assertEqual(txs[0].amount, 1150.00)
        self.assertEqual(txs[1].balance, 1300.00)

    def test_comma_en_headers(self):
        text = ("Date,Description,Amount\n"
                "2026-10-01,Salary demo,1150.00\n"
                "2026-10-02,Rent demo,-650.00\n")
        txs = parse_statement_text(text)
        self.assertEqual([t.amount for t in txs], [1150.00, -650.00])

    def test_debit_credit_columns(self):
        text = ("Data;Descrição;Débito;Crédito\n"
                "01/10/2026;VENCIMENTO DEMO;;1.150,00\n"
                "02/10/2026;RENDA DEMO;650,00;\n")
        txs = parse_statement_text(text)
        self.assertEqual([t.amount for t in txs], [1150.00, -650.00])

    def test_bad_headers_raise(self):
        with self.assertRaises(ValueError):
            parse_statement_text("Foo;Bar\n1;2\n")


class TestCategorize(unittest.TestCase):
    def test_categories(self):
        txs = [
            Transaction(date(2026, 10, 1), "VENCIMENTO EMPRESA DEMO", 1150),
            Transaction(date(2026, 10, 2), "RENDA MENSAL", -650),
            Transaction(date(2026, 10, 3), "SUPERMERCADO CENTRAL", -50),
            Transaction(date(2026, 10, 4), "STREAMING VIDEO PLUS", -9.99),
            Transaction(date(2026, 10, 5), "LOJA DESCONHECIDA", -10),
            Transaction(date(2026, 10, 6), "REEMBOLSO LOJA", 10),
        ]
        categorize_all(txs, load_rules())
        self.assertEqual([t.category for t in txs],
                         ["salary", "rent_housing", "groceries",
                          "subscriptions", "other", "income"])


class TestDetect(unittest.TestCase):
    def test_duplicate_charge(self):
        txs = [
            Transaction(date(2026, 11, 8), "SUPERMERCADO CENTRAL", -45.90),
            Transaction(date(2026, 11, 9), "SUPERMERCADO CENTRAL", -45.90),
            Transaction(date(2026, 11, 20), "SUPERMERCADO CENTRAL", -45.90),
        ]
        alerts = detect_duplicates(txs)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].kind, "duplicate_charge")

    def test_subscription_increase(self):
        txs = [
            Transaction(date(2026, 10, 5), "STREAMING VIDEO PLUS", -9.99,
                        category="subscriptions"),
            Transaction(date(2026, 11, 5), "STREAMING VIDEO PLUS", -12.99,
                        category="subscriptions"),
            Transaction(date(2026, 10, 6), "MUSICA STREAMING", -6.99,
                        category="subscriptions"),
            Transaction(date(2026, 11, 6), "MUSICA STREAMING", -6.99,
                        category="subscriptions"),
        ]
        alerts = detect_subscription_changes(txs)
        self.assertEqual(len(alerts), 1)
        self.assertIn("9.99", alerts[0].message)
        self.assertIn("12.99", alerts[0].message)

    def test_negative_balance(self):
        txs = [Transaction(date(2026, 11, 1), "RENDA", -650, balance=-20.0)]
        alerts = detect_negative_balance(txs)
        self.assertEqual(len(alerts), 1)


class TestReportOnDemoData(unittest.TestCase):
    def test_demo_report(self):
        txs = parse_statement_file(SAMPLE)
        self.assertEqual(len(txs), 60)
        report = build_report(txs)
        self.assertEqual(set(report["months"]), {"2026-10", "2026-11"})
        october = report["months"]["2026-10"]
        self.assertEqual(october["income"], 1450.00)
        self.assertAlmostEqual(october["net"],
                               october["income"] - october["expenses"],
                               places=2)
        kinds = {a["kind"] for a in report["alerts"]}
        self.assertIn("duplicate_charge", kinds)
        self.assertIn("subscription_price_increase", kinds)


if __name__ == "__main__":
    unittest.main()
