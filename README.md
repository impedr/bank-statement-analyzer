# Bank Statement Analyzer — extratos, categorias e alertas

**EN** — A local-first Python tool that turns a bank statement CSV export
into a clear monthly report: income vs expenses, top categories and
merchants, plus alerts for duplicate charges, subscription price
increases, unusually large expenses and negative-balance days. It works
from the command line or through an optional Telegram bot. No bank
login, no credentials, no data leaves your machine.

**PT** — Ferramenta em Python, 100% local, que transforma um extrato
bancário em CSV num relatório mensal claro: rendimentos vs despesas,
principais categorias e comerciantes, e alertas de cobranças
duplicadas, subidas de preço em subscrições, despesas fora do padrão e
dias com saldo negativo. Funciona na linha de comandos ou através de um
bot Telegram opcional. Sem login no banco, sem credenciais, sem enviar
dados para lado nenhum.

> Personal/portfolio project. The demo data is fictional. This is an
> analysis aid, not financial advice.

## The problem

Bank apps show movements, but rarely answer simple questions: *Where
did the money go this month? Was I charged twice? Did that subscription
get more expensive?* Exporting a CSV is safe and every bank supports
it — this project makes that export actually useful, without ever
asking for bank credentials.

## Features

- **Flexible CSV parsing** — auto-detects `;` / `,` delimiters, PT/EN
  headers (`Data/Date`, `Descrição/Description`, `Montante/Amount`,
  `Débito/Crédito`, `Saldo/Balance`), European numbers (`1.234,56`,
  `-45,90`) and ISO numbers, and `DD/MM/YYYY`, `YYYY-MM-DD`,
  `DD-MM-YYYY` dates.
- **Categorization** — keyword rules for salary, rent/housing,
  groceries, transport, subscriptions, utilities, dining, health,
  transfers, fees and more, editable in
  [`config/categories.json`](config/categories.json).
- **Alerts**
  - possible duplicate charges (same amount, similar description,
    within a few days);
  - subscription price increases versus the previous month;
  - unusually large expenses versus the category median;
  - negative-balance days (when the statement has a balance column).
- **Monthly report** — income, expenses, net, top categories, top
  merchants and alerts, as readable text/Markdown or JSON.
- **Optional Telegram bot** — send the bot a CSV document, get the
  summary and alerts back. The file is processed and deleted; nothing
  is stored.
- **Zero required dependencies** — the core is Python standard library
  only. `python-telegram-bot` is needed only for the bot.

## Architecture

```text
statement.csv
     |
     v
analyzer/parser.py      delimiter/header/number/date normalization
     |
     v
analyzer/categorize.py  keyword rules (config/categories.json)
     |
     +--------------------> analyzer/detect.py   duplicates, price
     |                                            rises, outliers,
     v                                            negative balance
analyzer/report.py      monthly totals + top categories/merchants
     |
     +--> analyzer/cli.py           text/Markdown or --json output
     +--> analyzer/telegram_bot.py  optional Telegram front-end
```

## Quickstart

```bash
git clone <this-repo>
cd bank-statement-analyzer

# Analyze the fictional demo statement (60 transactions, 2 months)
python3 -m analyzer sample_data/extrato_demo.csv

# Same report as JSON
python3 -m analyzer sample_data/extrato_demo.csv --json

# Your own export (stays on your machine)
python3 -m analyzer ~/Downloads/extrato.csv
```

Expected output (excerpt, demo data):

```text
# Bank statement report

Period: 2026-10-01 to 2026-11-30 (60 transactions)

## 2026-10

- Income:      1450.00 EUR
- Expenses:    1386.37 EUR
- Net:           63.63 EUR

Top categories:
  - rent_housing: 650.00 EUR
  - groceries: 356.50 EUR
  ...

## Alerts (2)

- [subscription_price_increase] Subscription price increase: streaming
  video plus went from 9.99 EUR (2026-10) to 12.99 EUR (2026-11).
- [duplicate_charge] Possible duplicate charge: SUPERMERCADO CENTRAL
  -45.90 EUR on 2026-11-08 and again on 2026-11-09.
```

The demo statement deliberately contains one duplicate charge and one
subscription price increase so both alerts fire.

## Telegram bot (optional)

```bash
pip install python-telegram-bot
cp .env.example .env        # fill in your own BotFather token
export $(grep -v '^#' .env | xargs)
python3 -m analyzer.telegram_bot
```

Then send the bot a `.csv` document and it replies with the summary and
alerts. The token lives only in your local `.env` — it is git-ignored
and never committed.

## Privacy & safety by design

- **CSV import only.** The tool never asks for bank logins, passwords,
  card numbers or account access.
- **Local processing.** The CLI runs entirely on your machine; the bot
  deletes the uploaded file right after analysis and stores nothing.
- **Fictional demo data.** `sample_data/extrato_demo.csv` is invented —
  generic merchant names, no real people or accounts.
- **Not financial advice.** Reports and alerts are descriptive; they do
  not recommend financial products or decisions.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

13 tests cover European/ISO number parsing, delimiter and header
detection, debit/credit columns, categorization, duplicate detection,
subscription price increases, negative balance and report totals on the
demo data.

## Tech stack

- Python 3.10+ (standard library only for the core)
- `python-telegram-bot` (optional, bot front-end only)
- `unittest` test suite

## Roadmap

- [ ] PDF statement import (text extraction)
- [ ] Month-over-month category comparison chart (text/SVG)
- [ ] Budget targets per category with overspend alerts
- [ ] OFX/QIF import

## Author

**Pedro Silva — IT Support Júnior, Oeiras/Lisboa**
LinkedIn: https://www.linkedin.com/in/pedro-silva-908450353/

Built as a personal/portfolio project to practice Python automation,
data parsing and alerting — the same skills used in IT support and
operations work.

## License

MIT — see [LICENSE](LICENSE).
