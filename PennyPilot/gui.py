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

# Restrained palette: ink/navy, teal, and warm coral, with generous white space.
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