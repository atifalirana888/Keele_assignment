from __future__ import annotations
import argparse
from datetime import date
from pathlib import Path
from pennypilot.bootstrap import add_data_arguments, open_service
from pennypilot.models import (
    EXPENSE_CATEGORIES, ValidationError, categories_for, money_display,
    validate_month,
)
from pennypilot.service import FinanceService, SORT_OPTIONS
from pennypilot.storage import DataFileError

RULE = "─" * 85

def ask(prompt: str, default: str = "") -> str:
    """Use enter for default; callers handle validation errors explicitly."""
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value if value else default

def ask_month(default: str) -> str:
    month = ask("Month (YYYY-MM)", default)
    validate_month(month)
    return month

def select_category(kind: str, current: str = "") -> str:
    options = categories_for(kind)
    print("Categories: " + "  |  ".join(options))
    return ask("Category", current if current in options else options[0])

def dashboard(service: FinanceService) -> None:
    month = ask_month(service.preferred_month())
    summary = service.summarize(month)
    print(f"\n  MONTHLY OVERVIEW   {month}\n{RULE}")
    print(f"  Income        {money_display(summary['income']):>18}")
    print(f"  Expenses      {money_display(summary['expenses']):>18}")
    print(f"  Net balance   {money_display(summary['balance']):>18}")
    print(f"  Entries       {summary['count']:>18}")
    print("\n  Spending by category:")
    if summary["spending_by_category"]:
        max_amount = max(summary["spending_by_category"].values())
        for category, amount in summary["spending_by_category"].items():
            bars = "█" * max(1, round(amount / max_amount * 22))
            print(f"  {category:<17} {money_display(amount):>14}  {bars}")
    else:
        print("  Nothing recorded yet for this month.")
    if summary["budgets"]:
        print("\n  Budget progress:")
        for item in summary["budgets"]:
            flag = "OVER BUDGET" if item["over"] else "on track"
            print(f"  {item['category']:<17} {money_display(item['spent'])} / "
                  f"{money_display(item['limit'])}  ({item['percent']:.0f}%) — {flag}")
    print(RULE)
