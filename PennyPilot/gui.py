from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from pennypilot.bootstrap import add_data_arguments, open_service
from pennypilot.models import (
    EXPENSE_CATEGORIES, INCOME_CATEGORIES, ValidationError, categories_for,
    money_display, validate_month,
)
from pennypilot.service import FinanceService, SORT_OPTIONS, ZERO
from pennypilot.storage import DataFileError


INK = "#17243B"
MUTED = "#748199"
SIDEBAR = "#217b7e"
SIDEBAR_HOVER = "#22344B"
TEAL = "#fcb728"
TEAL_LIGHT = "#E1F6F0"
CORAL = "#E76C6A"
CORAL_LIGHT = "#FCEAE8"
BACKGROUND = "#F4F7FB"
WHITE = "#FFFFFF"
LINE = "#E5EAF1"
BLUE = "#4F76C7"
PALE_BLUE = "#EAF1FE"
AMBER = "#D18A36"
BAR_PALETTE = (TEAL, "#5B86D7", "#D6A257", "#9072C4", "#E47785", "#5FABB0", "#8B9BAA")


def button(parent, text: str, command, *, kind: str = "primary", width: int | None = None):
    colors = {
        "primary": (TEAL, WHITE, "#07836F"),
        "light": (TEAL_LIGHT, "#087A6A", "#CCF0E6"),
        "neutral": (WHITE, INK, BACKGROUND),
        "danger": (CORAL_LIGHT, "#B94B4B", "#F9D8D7"),
        "dark": (SIDEBAR_HOVER, WHITE, "#2C425B"),
    }
    bg, fg, hover = colors[kind]
    widget = tk.Button(
        parent, text=text, command=command, bg=bg, fg=fg, activebackground=hover,
        activeforeground=fg, relief="flat", bd=0, cursor="hand2", padx=17, pady=10,
        font=("Segoe UI", 10, "bold"), highlightthickness=0,
        **({"width": width} if width else {}),
    )
    widget.bind("<Enter>", lambda _event: widget.configure(bg=hover))
    widget.bind("<Leave>", lambda _event: widget.configure(bg=bg))
    return widget


def label(parent, text: str, *, size: int = 10, color: str = INK,
          weight: str = "normal", bg: str | None = None, **kwargs):
    return tk.Label(
        parent, text=text, font=("Segoe UI", size, weight), fg=color,
        bg=bg or parent.cget("bg"), anchor="w", **kwargs,
    )


def panel(parent, *, padx: int = 23, pady: int = 21) -> tk.Frame:
    frame = tk.Frame(parent, bg=WHITE, highlightthickness=1, highlightbackground=LINE)
    return frame


def metric_card(parent, caption: str, value: str, detail: str, color: str, icon: str) -> tk.Frame:
    card = panel(parent)
    inner = tk.Frame(card, bg=WHITE)
    inner.pack(fill="both", expand=True, padx=17, pady=18)
    top = tk.Frame(inner, bg=WHITE)
    top.pack(fill="x")
    label(top, caption.upper(), size=9, weight="bold", color=MUTED, bg=WHITE).pack(side="left")
    chip = tk.Label(top, text=icon, bg=TEAL_LIGHT if color == TEAL else
                    CORAL_LIGHT if color == CORAL else PALE_BLUE,
                    fg=color, width=3, pady=5, font=("Segoe UI", 11, "bold"))
    chip.pack(side="right")
    label(inner, value, size=20, weight="bold", bg=WHITE).pack(anchor="w", pady=(14, 6))
    label(inner, detail, size=9, color=MUTED, bg=WHITE).pack(anchor="w")
    return card


class ScrollArea(tk.Frame):
    """Canvas-based vertical scroll area, using only standard Tkinter."""

    def __init__(self, parent):
        super().__init__(parent, bg=BACKGROUND)
        self.canvas = tk.Canvas(self, bg=BACKGROUND, highlightthickness=0, bd=0)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BACKGROUND)
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._resize_region)
        self.canvas.bind("<Configure>", self._resize_width)
        self.canvas.bind("<Enter>", lambda _e: self._wheel(True))
        self.canvas.bind("<Leave>", lambda _e: self._wheel(False))

    def _resize_region(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_width(self, event):
        self.canvas.itemconfigure(self.window, width=event.width)

    def _wheel(self, bind: bool) -> None:
        if bind:
            self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
            self.canvas.bind_all("<Button-4>", self._on_mousewheel)
            self.canvas.bind_all("<Button-5>", self._on_mousewheel)
        else:
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")

    def _on_mousewheel(self, event):
        amount = -1 if getattr(event, "num", None) == 4 else 1 if getattr(event, "num", None) == 5 else (-(event.delta // 120))
        self.canvas.yview_scroll(amount, "units")


class PennyPilotApp(tk.Tk):
    def __init__(self, service: FinanceService):
        super().__init__()
        self.service = service
        self.title("PennyPilot | Personal Finance Studio")
        self.configure(bg=BACKGROUND)
        self.geometry("1280x790")
        self.minsize(1010, 655)
        self._set_window_icon()
        self.month_var = tk.StringVar(value=service.preferred_month())
        self.search_var = tk.StringVar()
        self.kind_var = tk.StringVar(value="All types")
        self.category_var = tk.StringVar(value="All categories")
        self.sort_var = tk.StringVar(value=SORT_OPTIONS["newest"])
        self.current_page = "overview"
        self.status_var = tk.StringVar(value="Ready  •  Your changes are saved automatically")
        self.nav_buttons: dict[str, tk.Button] = {}
        self.filtered_rows = []
        self._configure_styles()
        self._build_shell()
        self.show_page("overview")
        self.bind_all("<Control-n>", self._keyboard_add)
        self.bind_all("<Control-N>", self._keyboard_add)
        self.bind_all("<Control-f>", self._keyboard_search)

    def _set_window_icon(self) -> None:
        image = tk.PhotoImage(width=32, height=32)
        image.put(SIDEBAR, to=(0, 0, 32, 32))
        for x in range(5, 27):
            image.put(TEAL, to=(x, 24 - min(15, (x - 4) // 2), x + 1, 28))
        self.iconphoto(True, image)
        self._icon_ref = image

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Pilot.Treeview", background=WHITE, fieldbackground=WHITE,
            foreground=INK, rowheight=40, font=("Segoe UI", 10), borderwidth=0,
        )
        style.configure(
            "Pilot.Treeview.Heading", background="#F7F9FC", foreground=MUTED,
            relief="flat", font=("Segoe UI", 9, "bold"), padding=(9, 13),
        )
        style.map("Pilot.Treeview", background=[("selected", "#DDF4EE")], foreground=[("selected", INK)])
        style.map("Pilot.Treeview.Heading", background=[("active", "#EFF3F7")])
        style.configure("Pilot.TCombobox", padding=8, fieldbackground=WHITE)
        style.configure("Pilot.Vertical.TScrollbar", background="#DCE4EC")

    def _build_shell(self) -> None:
        shell = tk.Frame(self, bg=BACKGROUND)
        shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, width=226, bg=SIDEBAR)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        logo = tk.Frame(self.sidebar, bg=SIDEBAR)
        logo.pack(fill="x", padx=25, pady=(34, 50))
        mark = tk.Canvas(logo, width=39, height=39, bg=SIDEBAR, highlightthickness=0)
        mark.pack(side="left", padx=(0, 10))
        mark.create_oval(1, 1, 37, 37, fill=TEAL, outline=TEAL)
        mark.create_line(9, 24, 17, 17, 23, 21, 31, 11, fill=WHITE, width=3, capstyle="round", joinstyle="round")
        brand = tk.Frame(logo, bg=SIDEBAR)
        brand.pack(side="left")
        label(brand, "PennyPilot", size=16, weight="bold", bg=SIDEBAR, color=WHITE).pack(anchor="w")
        label(brand, "FINANCE STUDIO", size=8, weight="bold", bg=SIDEBAR, color="#7C95AF").pack(anchor="w", pady=(1, 0))
        label(self.sidebar, "WORKSPACE", size=9, weight="bold", bg=SIDEBAR, color="#7087A1").pack(anchor="w", padx=28, pady=(0, 16))
        for key, name, symbol in (
            ("overview", "Overview", "▦"),
            ("transactions", "Transactions", "⇄"),
            ("budgets", "Budgets", "◉"),
            ("about", "Getting started", "?"),
        ):
            nav = tk.Button(
                self.sidebar, text=f"   {symbol}    {name}", anchor="w",
                font=("Segoe UI", 11, "bold"), bg=SIDEBAR, fg="#AEBED0",
                relief="flat", bd=0, padx=18, pady=14, activebackground=SIDEBAR_HOVER,
                activeforeground=WHITE, cursor="hand2", highlightthickness=0,
                command=lambda page=key: self.show_page(page),
            )
            nav.pack(fill="x", padx=13, pady=2)
            self.nav_buttons[key] = nav
        tk.Frame(self.sidebar, bg=SIDEBAR).pack(fill="both", expand=True)
        info = tk.Frame(self.sidebar, bg="#1B2D43", padx=17, pady=16)
        info.pack(fill="x", padx=14, pady=(0, 27))
        label(info, "SMART MONEY HABITS", color="#8EDCCE", size=8, weight="bold", bg="#1B2D43").pack(anchor="w")
        label(info, "Plan more. Worry less.", color=WHITE, size=10, weight="bold", bg="#1B2D43").pack(anchor="w", pady=(7, 4))
        label(info, "Private, offline and yours.", color="#A8BCD1", size=9, bg="#1B2D43").pack(anchor="w")

        self.main = tk.Frame(shell, bg=BACKGROUND)
        self.main.pack(side="left", fill="both", expand=True)
        self.header = tk.Frame(self.main, bg=BACKGROUND)
        self.header.pack(fill="x", padx=36, pady=(27, 19))
        self.content = tk.Frame(self.main, bg=BACKGROUND)
        self.content.pack(fill="both", expand=True, padx=(36, 26), pady=(0, 9))
        statusbar = tk.Frame(self.main, bg=BACKGROUND)
        statusbar.pack(side="bottom", fill="x", padx=36, pady=(4, 12))
        tk.Frame(statusbar, bg=LINE, height=1).pack(fill="x", pady=(0, 10))
        label(statusbar, "●  LOCAL DATA  ·  NO ACCOUNT NEEDED", color=TEAL, size=8, weight="bold").pack(side="right")
        label(statusbar, "", color=MUTED, size=9, textvariable=self.status_var).pack(side="left")

    def _status(self, text: str) -> None:
        self.status_var.set(text)

    def _header(self, title: str, subtitle: str, *, month: bool = True) -> None:
        for child in self.header.winfo_children():
            child.destroy()
        title_frame = tk.Frame(self.header, bg=BACKGROUND)
        title_frame.pack(side="left", fill="x", expand=True)
        label(title_frame, title, size=25, weight="bold").pack(anchor="w")
        label(title_frame, subtitle, size=10, color=MUTED).pack(anchor="w", pady=(4, 0))
        right = tk.Frame(self.header, bg=BACKGROUND)
        right.pack(side="right", padx=(12, 0))
        if month:
            label(right, "MONTH  (* = ALL)" if self.current_page == "transactions" else "MONTH",
                  size=8, color=MUTED, weight="bold").pack(side="left", padx=(0, 9))
            entry = tk.Entry(right, textvariable=self.month_var, width=9, font=("Segoe UI", 11, "bold"),
                             fg=INK, bg=WHITE, relief="flat", highlightthickness=1,
                             highlightbackground=LINE, highlightcolor=TEAL, justify="center")
            entry.pack(side="left", ipady=10)
            entry.bind("<Return>", lambda _event: self._change_month())
            button(right, "Go", self._change_month, kind="light").pack(side="left", padx=(8, 0))

    def _clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()

    def _change_month(self) -> None:
        try:
            if not (self.current_page == "transactions" and self.month_var.get() == "*"):
                validate_month(self.month_var.get())
            self.show_page(self.current_page)
        except ValidationError as exc:
            messagebox.showwarning("Check month", str(exc), parent=self)

    def _keyboard_add(self, _event=None):
        self.open_transaction_editor()
        return "break"

    def _keyboard_search(self, _event=None):
        self.show_page("transactions")
        if hasattr(self, "search_entry") and self.search_entry.winfo_exists():
            self.search_entry.focus_set()
        return "break"

    def show_page(self, page: str) -> None:
        if page in ("overview", "budgets") and self.month_var.get() == "*":
            self.month_var.set(self.service.preferred_month())
        self.current_page = page
        for key, nav in self.nav_buttons.items():
            nav.configure(bg=SIDEBAR_HOVER if key == page else SIDEBAR,
                          fg=WHITE if key == page else "#AEBED0")
        self._clear_content()
        if page == "overview":
            self._header("Your money, at a glance", "A clearer picture of what comes in and goes out.")
            self._build_overview()
        elif page == "transactions":
            self._header("Transactions", "Find, organise and export every movement.")
            self._build_transactions()
        elif page == "budgets":
            self._header("Monthly budgets", "Give each category a plan and stay on track.")
            self._build_budgets()
        else:
            self._header("Getting started", "Your quick guide to PennyPilot.", month=False)
            self._build_about()

    def _build_overview(self) -> None:
        try:
            summary = self.service.summarize(self.month_var.get())
        except ValidationError as exc:
            messagebox.showerror("Invalid month", str(exc), parent=self)
            return
        area = ScrollArea(self.content)
        area.pack(fill="both", expand=True)
        body = area.inner
        actions = tk.Frame(body, bg=BACKGROUND)
        actions.pack(fill="x", pady=(1, 19))
        label(actions, "MONTHLY SNAPSHOT", size=9, color=MUTED, weight="bold").pack(side="left")
        button(actions, "+  Add transaction", self.open_transaction_editor).pack(side="right")
        cards = tk.Frame(body, bg=BACKGROUND)
        cards.pack(fill="x", pady=(0, 18))
        metrics = (
            ("Total income", money_display(summary["income"]), "Money received this month", TEAL, "↗"),
            ("Total spending", money_display(summary["expenses"]), "Money spent this month", CORAL, "↘"),
            ("Net balance", money_display(summary["balance"]), "Income minus spending", BLUE, "≈"),
        )
        for i, args in enumerate(metrics):
            metric_card(cards, *args).pack(side="left", fill="both", expand=True, padx=(0, 12 if i < 2 else 0))
        split = tk.Frame(body, bg=BACKGROUND)
        split.pack(fill="x", pady=(0, 18))
        split.grid_columnconfigure(0, weight=3)
        split.grid_columnconfigure(1, weight=2)
        spend_card = panel(split)
        spend_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self._heading(spend_card, "Spending breakdown", "Where your money went this month")
        spend = summary["spending_by_category"]
        if spend:
            longest = max(spend.values())
            for index, (category, amount) in enumerate(list(spend.items())[:6]):
                self._progress_row(spend_card, category, money_display(amount),
                                   float(amount / longest), BAR_PALETTE[index % len(BAR_PALETTE)])
        else:
            self._empty_message(spend_card, "No expenses yet", "Add an expense to see your spending breakdown.")
        tk.Frame(spend_card, bg=WHITE, height=15).pack()
        budget_card = panel(split)
        budget_card.grid(row=0, column=1, sticky="nsew")
        self._heading(budget_card, "Budget health", "Your spending against planned limits")
        if summary["budgets"]:
            over = sum(1 for b in summary["budgets"] if b["over"])
            sticker = tk.Frame(budget_card, bg=CORAL_LIGHT if over else TEAL_LIGHT)
            sticker.pack(fill="x", padx=21, pady=(3, 14))
            label(sticker, f"{'!  ' + str(over) + ' over limit' if over else '✓  All budgets on track'}",
                  size=10, color=CORAL if over else TEAL, weight="bold",
                  bg=CORAL_LIGHT if over else TEAL_LIGHT).pack(anchor="w", padx=12, pady=13)
            for row in summary["budgets"][:4]:
                self._progress_row(budget_card, row["category"],
                                   f"{row['percent']:.0f}%", min(1.0, float(row["percent"]) / 100),
                                   CORAL if row["over"] else TEAL)
        else:
            self._empty_message(budget_card, "No budgets planned", "Create a monthly limit to keep spending in check.")
        button(budget_card, "View all budgets   →", lambda: self.show_page("budgets"), kind="light").pack(anchor="w", padx=21, pady=(10, 20))

        recent_card = panel(body)
        recent_card.pack(fill="x", pady=(0, 23))
        heading = tk.Frame(recent_card, bg=WHITE)
        heading.pack(fill="x", padx=23, pady=(19, 13))
        label(heading, "Latest activity", size=13, weight="bold", bg=WHITE).pack(side="left")
        button(heading, "View all  →", lambda: self.show_page("transactions"), kind="light").pack(side="right")
        recent = self.service.list_transactions(month=self.month_var.get())[:5]
        if not recent:
            self._empty_message(recent_card, "Nothing recorded for this month", "Use Add transaction to get started.")
        for index, t in enumerate(recent):
            row = tk.Frame(recent_card, bg=WHITE)
            row.pack(fill="x", padx=23, pady=(8, 10))
            symbol = "↗" if t.kind == "income" else "↘"
            tile = tk.Label(row, text=symbol, bg=TEAL_LIGHT if t.kind == "income" else CORAL_LIGHT,
                            fg=TEAL if t.kind == "income" else CORAL,
                            font=("Segoe UI", 13, "bold"), width=3, pady=8)
            tile.pack(side="left", padx=(0, 12))
            detail = tk.Frame(row, bg=WHITE)
            detail.pack(side="left", fill="x", expand=True)
            label(detail, t.description, size=10, weight="bold", bg=WHITE).pack(anchor="w")
            label(detail, f"{t.category}   ·   {t.date}", size=9, bg=WHITE, color=MUTED).pack(anchor="w", pady=(2, 0))
            label(row, f"{'+' if t.kind == 'income' else '−'}{money_display(t.amount)}",
                  size=11, color=TEAL if t.kind == "income" else INK, weight="bold", bg=WHITE).pack(side="right")
            if index < len(recent) - 1:
                tk.Frame(recent_card, bg=LINE, height=1).pack(fill="x", padx=23)
        tk.Frame(recent_card, height=11, bg=WHITE).pack()

    def _heading(self, parent, title: str, subtitle: str) -> None:
        frame = tk.Frame(parent, bg=WHITE)
        frame.pack(fill="x", padx=21, pady=(20, 20))
        label(frame, title, size=13, weight="bold", bg=WHITE).pack(anchor="w")
        label(frame, subtitle, size=9, color=MUTED, bg=WHITE).pack(anchor="w", pady=(4, 0))

    def _progress_row(self, parent, name: str, value: str, fraction: float, color: str) -> None:
        frame = tk.Frame(parent, bg=WHITE)
        frame.pack(fill="x", padx=21, pady=(0, 17))
        line = tk.Frame(frame, bg=WHITE)
        line.pack(fill="x")
        label(line, name, size=9, bg=WHITE, weight="bold").pack(side="left")
        label(line, value, size=9, bg=WHITE, color=MUTED).pack(side="right")
        canvas = tk.Canvas(frame, height=9, highlightthickness=0, bg=WHITE)
        canvas.pack(fill="x", pady=(8, 0))
        def draw(event):
            canvas.delete("all")
            width = max(2, event.width)
            canvas.create_rectangle(0, 0, width, 9, fill="#E9EFF5", outline="")
            fill = max(0, int(width * min(1.0, fraction)))
            if fill:
                canvas.create_rectangle(0, 0, fill, 9, fill=color, outline="")
        canvas.bind("<Configure>", draw)

    def _empty_message(self, parent, title: str, subtitle: str) -> None:
        box = tk.Frame(parent, bg=WHITE)
        box.pack(fill="x", padx=21, pady=(14, 22))
        label(box, "○", size=21, color="#BBC7D5", bg=WHITE).pack(anchor="w")
        label(box, title, size=10, weight="bold", bg=WHITE).pack(anchor="w", pady=(7, 2))
        label(box, subtitle, size=9, color=MUTED, bg=WHITE, wraplength=300).pack(anchor="w")

    def _build_transactions(self) -> None:
        controls = panel(self.content)
        controls.pack(fill="x", pady=(0, 15))
        searchrow = tk.Frame(controls, bg=WHITE)
        searchrow.pack(fill="x", padx=19, pady=(17, 12))
        label(searchrow, "SEARCH & FILTER", size=9, weight="bold", color=MUTED, bg=WHITE).pack(side="left")
        button(searchrow, "+  Add new", self.open_transaction_editor).pack(side="right")
        filters = tk.Frame(controls, bg=WHITE)
        filters.pack(fill="x", padx=19, pady=(0, 16))
        self.search_entry = tk.Entry(filters, textvariable=self.search_var, bg="#F8FAFD", fg=INK,
                                     font=("Segoe UI", 10), relief="flat", highlightthickness=1,
                                     highlightbackground=LINE, highlightcolor=TEAL)
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 9))
        self.search_entry.bind("<Return>", lambda _e: self._refresh_transactions())
        self.search_entry.bind("<KeyRelease>", lambda _e: self.after_idle(self._refresh_transactions))
        kind = ttk.Combobox(filters, textvariable=self.kind_var,
                            values=("All types", "Income", "Expense"), state="readonly",
                            width=12, style="Pilot.TCombobox")
        kind.pack(side="left", padx=(0, 8))
        kind.bind("<<ComboboxSelected>>", lambda _e: self._refresh_transactions())
        categories = ttk.Combobox(filters, textvariable=self.category_var,
                                  values=("All categories", *dict.fromkeys((*EXPENSE_CATEGORIES, *INCOME_CATEGORIES))),
                                  state="readonly", width=16, style="Pilot.TCombobox")
        categories.pack(side="left", padx=(0, 8))
        categories.bind("<<ComboboxSelected>>", lambda _e: self._refresh_transactions())
        self.sort_combo = ttk.Combobox(filters, textvariable=self.sort_var,
                                       values=tuple(SORT_OPTIONS.values()), state="readonly",
                                       width=18, style="Pilot.TCombobox")
        self.sort_combo.pack(side="left")
        self.sort_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_transactions())

        toolbar = tk.Frame(self.content, bg=BACKGROUND)
        toolbar.pack(fill="x", pady=(1, 13))
        self.count_label = label(toolbar, "", size=10, weight="bold")
        self.count_label.pack(side="left")
        self.amount_label = label(toolbar, "", size=9, color=MUTED)
        self.amount_label.pack(side="left", padx=(16, 0))
        button(toolbar, "Export CSV", self._export_csv, kind="light").pack(side="right")
        button(toolbar, "Delete selected", self._delete_selected, kind="danger").pack(side="right", padx=(0, 8))
        button(toolbar, "Edit selected", self._edit_selected, kind="neutral").pack(side="right", padx=(0, 8))

        table_panel = panel(self.content)
        table_panel.pack(fill="both", expand=True, pady=(0, 4))
        self.tree = ttk.Treeview(
            table_panel, columns=("date", "type", "category", "description", "amount", "note"),
            show="headings", style="Pilot.Treeview", selectmode="browse",
        )
        widths = {"date": 104, "type": 85, "category": 130, "description": 200, "amount": 119, "note": 150}
        for name, width in widths.items():
            self.tree.heading(name, text=name.upper())
            self.tree.column(name, width=width, minwidth=65,
                             anchor="e" if name == "amount" else "w", stretch=name in ("description", "note"))
        self.tree.tag_configure("income", foreground=TEAL)
        self.tree.tag_configure("expense", foreground=INK)
        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda _e: self._edit_selected())
        self.tree.bind("<Delete>", lambda _e: self._delete_selected())
        self._refresh_transactions()

    def _filters(self) -> dict:
        kind = self.kind_var.get().lower().replace("all types", "all")
        category = self.category_var.get().replace("All categories", "all")
        sort = next((key for key, val in SORT_OPTIONS.items() if val == self.sort_var.get()), "newest")
        return {"month": None if self.month_var.get() == "*" else self.month_var.get(),
                "kind": kind, "category": category,
                "search": self.search_var.get(), "sort": sort}

    def _refresh_transactions(self) -> None:
        if not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
        try:
            self.filtered_rows = self.service.list_transactions(**self._filters())
        except ValidationError as exc:
            self._status(str(exc))
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        total_income = ZERO
        total_expense = ZERO
        for t in self.filtered_rows:
            if t.kind == "income":
                total_income += t.amount
            else:
                total_expense += t.amount
            self.tree.insert("", "end", iid=t.id, tags=(t.kind,), values=(
                t.date, t.kind.title(), t.category, t.description,
                ("+" if t.kind == "income" else "−") + money_display(t.amount),
                t.note or "—",
            ))
        self.count_label.configure(text=f"{len(self.filtered_rows)} transactions")
        self.amount_label.configure(text=f"Income {money_display(total_income)}   ·   Spending {money_display(total_expense)}")

    def _selected_id(self) -> str | None:
        if not hasattr(self, "tree") or not self.tree.winfo_exists():
            return None
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Select a transaction", "Select one row in the table first.", parent=self)
            return None
        return selected[0]

    def _edit_selected(self) -> None:
        selected = self._selected_id()
        if selected:
            self.open_transaction_editor(selected)

    def _delete_selected(self) -> None:
        selected = self._selected_id()
        if not selected:
            return
        t = self.service.get_transaction(selected)
        if not messagebox.askyesno(
            "Confirm deletion", f"Delete '{t.description}' ({money_display(t.amount)})?\n\nThis cannot be undone.",
            icon="warning", parent=self,
        ):
            return
        try:
            self.service.delete_transaction(selected)
            self._status(f"Deleted {t.description}  ·  Saved")
            self.show_page(self.current_page)
        except (ValidationError, DataFileError, OSError) as exc:
            messagebox.showerror("Could not delete", str(exc), parent=self)

    def _export_csv(self) -> None:
        destination = filedialog.asksaveasfilename(
            parent=self, title="Export filtered transactions", defaultextension=".csv",
            initialfile=f"pennypilot_{self.month_var.get()}.csv",
            filetypes=[("CSV spreadsheet", "*.csv"), ("All files", "*.*")],
        )
        if not destination:
            return
        try:
            count = self.service.export_csv(destination, **self._filters())
            self._status(f"Exported {count} transactions  ·  {destination}")
            messagebox.showinfo("Export complete", f"Saved {count} transactions to:\n{destination}", parent=self)
        except (ValidationError, OSError) as exc:
            messagebox.showerror("Export failed", str(exc), parent=self)

    def _build_budgets(self) -> None:
        try:
            summary = self.service.summarize(self.month_var.get())
        except ValidationError as exc:
            messagebox.showerror("Invalid month", str(exc), parent=self)
            return
        scroll = ScrollArea(self.content)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner
        actions = tk.Frame(body, bg=BACKGROUND)
        actions.pack(fill="x", pady=(2, 18))
        label(actions, "MAKE A PLAN FOR EACH CATEGORY", size=9, color=MUTED, weight="bold").pack(side="left")
        button(actions, "+  Create budget", self.open_budget_editor).pack(side="right")
        cards = tk.Frame(body, bg=BACKGROUND)
        cards.pack(fill="x", pady=(0, 17))
        for index, spec in enumerate((
            ("Total planned", money_display(summary["total_budget"]), "Combined monthly limits", BLUE, "≡"),
            ("Spent on planned", money_display(summary["budgeted_spending"]), "Expenses in budgeted categories", CORAL, "↘"),
            ("Not yet planned", money_display(summary["unbudgeted_spending"]), "Spending outside your budgets", TEAL, "+"),
        )):
            metric_card(cards, *spec).pack(side="left", fill="both", expand=True, padx=(0, 12 if index < 2 else 0))
        frame = panel(body)
        frame.pack(fill="x", pady=(0, 22))
        self._heading(frame, "Your category budgets", f"Tracking limits for {self.month_var.get()}")
        if not summary["budgets"]:
            self._empty_message(frame, "Start with your first budget", "Set a monthly cap for groceries, shopping or another expense category.")
            button(frame, "Set your first limit", self.open_budget_editor).pack(anchor="w", padx=21, pady=(0, 23))
            return
        for budget in summary["budgets"]:
            section = tk.Frame(frame, bg=WHITE)
            section.pack(fill="x", padx=21, pady=(0, 17))
            title_row = tk.Frame(section, bg=WHITE)
            title_row.pack(fill="x")
            label(title_row, budget["category"], size=11, weight="bold", bg=WHITE).pack(side="left")
            button(title_row, "Remove", lambda c=budget["category"]: self._remove_budget(c),
                   kind="danger").pack(side="right")
            button(title_row, "Edit limit", lambda c=budget["category"]: self.open_budget_editor(c),
                   kind="light").pack(side="right", padx=(0, 8))
            amount_row = tk.Frame(section, bg=WHITE)
            amount_row.pack(fill="x", pady=(6, 0))
            label(amount_row, f"{money_display(budget['spent'])} spent of {money_display(budget['limit'])}",
                  color=MUTED, size=9, bg=WHITE).pack(side="left")
            label(amount_row, f"{budget['percent']:.0f}%  ·  {'Over budget' if budget['over'] else 'On track'}",
                  color=CORAL if budget["over"] else TEAL, size=9, weight="bold", bg=WHITE).pack(side="right")
            canvas = tk.Canvas(section, height=11, bg=WHITE, highlightthickness=0)
            canvas.pack(fill="x", pady=(10, 8))
            fraction = min(1.0, float(budget["percent"]) / 100)
            color = CORAL if budget["over"] else TEAL
            def redraw(event, bar=canvas, amount=fraction, fill=color):
                bar.delete("all")
                width = event.width
                bar.create_rectangle(0, 0, width, 11, fill="#E9EFF5", outline="")
                if amount:
                    bar.create_rectangle(0, 0, width * amount, 11, fill=fill, outline="")
            canvas.bind("<Configure>", redraw)
            tk.Frame(frame, bg=LINE, height=1).pack(fill="x", padx=21, pady=(0, 15))
        label(frame, "Limits apply to one month only. Expenses are calculated automatically from transactions.",
              size=9, color=MUTED, bg=WHITE, wraplength=630).pack(anchor="w", padx=21, pady=(0, 20))

    def _remove_budget(self, category: str) -> None:
        month = self.month_var.get()
        if not messagebox.askyesno("Remove budget", f"Remove {category} budget for {month}?\nYour transactions will be kept.", parent=self):
            return
        try:
            self.service.remove_budget(month, category)
            self._status(f"Removed {category} limit  ·  Saved")
            self.show_page(self.current_page)
        except (ValidationError, DataFileError, OSError) as exc:
            messagebox.showerror("Cannot remove budget", str(exc), parent=self)

    def _build_about(self) -> None:
        area = ScrollArea(self.content)
        area.pack(fill="both", expand=True)
        body = area.inner
        welcome = panel(body)
        welcome.pack(fill="x", pady=(0, 17))
        label(welcome, "Good decisions start with a clear view.", size=20, weight="bold", bg=WHITE).pack(anchor="w", padx=25, pady=(26, 9))
        label(welcome, "PennyPilot keeps your income, expenses, categories and monthly limits in one private place.",
              size=11, bg=WHITE, color=MUTED, wraplength=710).pack(anchor="w", padx=25)
        button(welcome, "+  Record a transaction", self.open_transaction_editor).pack(anchor="w", padx=25, pady=(20, 27))
        steps = (
            ("01", "Record an income or expense", "Select Transactions → Add new, then enter a date, category, amount and description."),
            ("02", "Explore spending", "Use the Overview chart or search, sort and filter the transaction table."),
            ("03", "Set monthly limits", "Open Budgets and set a limit for groceries, housing or any expense category."),
            ("04", "Export your records", "Choose Export CSV in Transactions; the exported file reflects the current filters."),
            ("05", "Use the terminal too", "Run python cli.py (or python cli.py --demo) to access the very same records."),
        )
        for number, title, detail in steps:
            card = panel(body)
            card.pack(fill="x", pady=(0, 10))
            row = tk.Frame(card, bg=WHITE)
            row.pack(fill="x", padx=23, pady=17)
            label(row, number, size=15, color=TEAL, weight="bold", bg=WHITE).pack(side="left", padx=(0, 25))
            copy = tk.Frame(row, bg=WHITE)
            copy.pack(side="left", fill="x", expand=True)
            label(copy, title, size=11, weight="bold", bg=WHITE).pack(anchor="w")
            label(copy, detail, size=9, bg=WHITE, color=MUTED, wraplength=780).pack(anchor="w", pady=(5, 0))
        label(body, "KEYBOARD SHORTCUTS   Ctrl+N  Add transaction      Ctrl+F  Find transactions",
              size=9, color=MUTED, weight="bold").pack(anchor="w", pady=(12, 25))

    def open_transaction_editor(self, transaction_id: str | None = None) -> None:
        try:
            existing = self.service.get_transaction(transaction_id) if transaction_id else None
        except ValidationError as exc:
            messagebox.showerror("Transaction unavailable", str(exc), parent=self)
            return
        editor = tk.Toplevel(self)
        editor.title("Edit transaction" if existing else "New transaction")
        editor.configure(bg=WHITE)
        editor.resizable(False, False)
        editor.transient(self)
        editor.grab_set()
        self._center_dialog(editor, 495, 630)
        header = tk.Frame(editor, bg=SIDEBAR)
        header.pack(fill="x")
        label(header, "Edit transaction" if existing else "Add a transaction", size=18,
              weight="bold", bg=SIDEBAR, color=WHITE).pack(anchor="w", padx=28, pady=(23, 4))
        label(header, "Keep every pound accounted for.", size=10, bg=SIDEBAR,
              color="#BDCDDC").pack(anchor="w", padx=28, pady=(0, 20))
        footer = tk.Frame(editor, bg=WHITE)
        footer.pack(side="bottom", fill="x", padx=29, pady=(10, 23))
        fields = tk.Frame(editor, bg=WHITE)
        fields.pack(fill="both", expand=True, padx=29, pady=(23, 5))
        vars = {
            "date": tk.StringVar(value=existing.date if existing else date.today().isoformat()),
            "kind": tk.StringVar(value=(existing.kind if existing else "expense")),
            "category": tk.StringVar(value=existing.category if existing else "Groceries"),
            "description": tk.StringVar(value=existing.description if existing else ""),
            "amount": tk.StringVar(value=str(existing.amount) if existing else ""),
        }

        def make_entry(caption: str, variable: tk.StringVar):
            label(fields, caption.upper(), size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 6))
            control = tk.Entry(fields, textvariable=variable, bg="#F8FAFD", fg=INK,
                               font=("Segoe UI", 11), relief="flat", highlightthickness=1,
                               highlightbackground=LINE, highlightcolor=TEAL)
            control.pack(fill="x", ipady=8, pady=(0, 14))
            return control

        label(fields, "TYPE", size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 5))
        type_selector = ttk.Combobox(fields, textvariable=vars["kind"],
                                     values=("expense", "income"), state="readonly",
                                     style="Pilot.TCombobox")
        type_selector.pack(fill="x", pady=(0, 14))
        label(fields, "CATEGORY", size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 5))
        category_selector = ttk.Combobox(fields, textvariable=vars["category"], state="readonly",
                                         style="Pilot.TCombobox")
        category_selector.pack(fill="x", pady=(0, 14))
        def refresh_category(_event=None):
            allowed = categories_for(vars["kind"].get())
            category_selector.configure(values=allowed)
            if vars["category"].get() not in allowed:
                vars["category"].set(allowed[0])
        type_selector.bind("<<ComboboxSelected>>", refresh_category)
        refresh_category()
        date_entry = make_entry("Date (YYYY-MM-DD)", vars["date"])
        description_entry = make_entry("Description", vars["description"])
        amount_entry = make_entry("Amount (£)", vars["amount"])
        label(fields, "NOTE (OPTIONAL)", size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 6))
        note_entry = tk.Text(fields, height=2, bg="#F8FAFD", fg=INK, font=("Segoe UI", 10),
                             relief="flat", highlightthickness=1, highlightbackground=LINE,
                             highlightcolor=TEAL, padx=8, pady=7, wrap="word")
        note_entry.pack(fill="x")
        if existing:
            note_entry.insert("1.0", existing.note)
        def save() -> None:
            data = {name: variable.get() for name, variable in vars.items()}
            data["note"] = note_entry.get("1.0", "end-1c")
            try:
                if existing:
                    self.service.edit_transaction(existing.id, **data)
                else:
                    self.service.add_transaction(**data)
            except (ValidationError, DataFileError, OSError) as exc:
                messagebox.showwarning("Please check your entry", str(exc), parent=editor)
                return
            editor.destroy()
            self._status(f"{'Updated' if existing else 'Added'} {data['description']}  ·  Saved")
            self.show_page(self.current_page)
        button(footer, "Save changes" if existing else "Save transaction", save).pack(side="right")
        button(footer, "Cancel", editor.destroy, kind="neutral").pack(side="right", padx=(0, 9))
        editor.bind("<Escape>", lambda _e: editor.destroy())
        description_entry.focus_set()

    def open_budget_editor(self, category: str | None = None) -> None:
        month = self.month_var.get()
        try:
            validate_month(month)
        except ValidationError as exc:
            messagebox.showwarning("Check month", str(exc), parent=self)
            return
        editor = tk.Toplevel(self)
        editor.title("Set monthly budget")
        editor.configure(bg=WHITE)
        editor.resizable(False, False)
        editor.transient(self)
        editor.grab_set()
        self._center_dialog(editor, 450, 350)
        header = tk.Frame(editor, bg=SIDEBAR)
        header.pack(fill="x")
        label(header, "Set a monthly limit", size=17, color=WHITE, bg=SIDEBAR, weight="bold").pack(anchor="w", padx=27, pady=(22, 4))
        label(header, f"PLAN FOR {month}", size=9, color="#9EB6CB", bg=SIDEBAR, weight="bold").pack(anchor="w", padx=27, pady=(0, 20))
        form = tk.Frame(editor, bg=WHITE)
        form.pack(fill="x", padx=27, pady=(24, 2))
        label(form, "EXPENSE CATEGORY", size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 7))
        category_var = tk.StringVar(value=category or "Groceries")
        selector = ttk.Combobox(form, textvariable=category_var, values=EXPENSE_CATEGORIES,
                                state="readonly", style="Pilot.TCombobox")
        selector.pack(fill="x", pady=(0, 17))
        label(form, "MONTHLY LIMIT (£)", size=9, color=MUTED, weight="bold", bg=WHITE).pack(anchor="w", pady=(0, 7))
        existing = self.service.get_budgets(month)
        amount_var = tk.StringVar(value=str(existing.get(category_var.get(), "")))
        def category_changed(_event=None):
            amount_var.set(str(existing.get(category_var.get(), "")))
        selector.bind("<<ComboboxSelected>>", category_changed)
        amount = tk.Entry(form, textvariable=amount_var, font=("Segoe UI", 12), fg=INK, bg="#F8FAFD",
                          relief="flat", highlightthickness=1, highlightbackground=LINE,
                          highlightcolor=TEAL)
        amount.pack(fill="x", ipady=10)
        footer = tk.Frame(editor, bg=WHITE)
        footer.pack(fill="x", padx=27, pady=(23, 17))
        def save() -> None:
            try:
                self.service.set_budget(month, category_var.get(), amount_var.get())
            except (ValidationError, DataFileError, OSError) as exc:
                messagebox.showwarning("Check your budget", str(exc), parent=editor)
                return
            editor.destroy()
            self._status(f"Saved {category_var.get()} budget for {month}")
            self.show_page(self.current_page)
        button(footer, "Save budget", save).pack(side="right")
        button(footer, "Cancel", editor.destroy, kind="neutral").pack(side="right", padx=(0, 8))
        editor.bind("<Escape>", lambda _e: editor.destroy())
        amount.focus_set()

    def _center_dialog(self, dialog: tk.Toplevel, width: int, height: int) -> None:
        self.update_idletasks()
        x = self.winfo_rootx() + max(10, (self.winfo_width() - width) // 2)
        y = self.winfo_rooty() + max(10, (self.winfo_height() - height) // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")


def main() -> int:
    parser = argparse.ArgumentParser(description="PennyPilot desktop GUI")
    add_data_arguments(parser)
    args = parser.parse_args()
    try:
        service = open_service(args)
    except (DataFileError, OSError) as exc:
        print(f"Could not open PennyPilot data: {exc}", file=sys.stderr)
        return 1
    try:
        app = PennyPilotApp(service)
        app.mainloop()
    except tk.TclError as exc:
        print(f"Tkinter could not start: {exc}\nThis app requires a desktop display.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())