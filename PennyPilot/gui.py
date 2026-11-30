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