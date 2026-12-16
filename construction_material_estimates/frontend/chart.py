"""Cost charts drawn on a Tk canvas (no extra libraries): by category or by item."""
import tkinter as tk
from tkinter import ttk

from backend.utils import money

PALETTE = ["#2f6fed", "#e08a00", "#1f9d55", "#d64545", "#8e44ad", "#16a5a5", "#c0792b", "#5c6bc0"]


class ChartPage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.ctx, self.theme = app.ctx, app.themes.theme
        ttk.Label(self, text="Cost Charts", style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=8)
        self.mode = tk.StringVar(value="category")
        for text, value in (("By category", "category"), ("By item", "item")):
            ttk.Radiobutton(bar, text=text, value=value, variable=self.mode, command=self.draw).pack(side="left", padx=6)
        self.canvas = tk.Canvas(self, bg=self.theme.surface, highlightthickness=1, highlightbackground=self.theme.border)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.draw())

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        project = self.ctx.project
        data = {}
        if project:
            data = self.ctx.reports.category_costs(project) if self.mode.get() == "category" else self.ctx.reports.item_costs(project)
        if not data or sum(data.values()) == 0:
            c.create_text(w / 2, h / 2, fill=self.theme.muted, font=("Segoe UI", 12),
                          text="No data yet. Open a project and add some items." if not project else "This project has no items yet.")
            return
        items = sorted(data.items(), key=lambda kv: -kv[1])
        total, top = sum(data.values()), max(data.values())
        title = f"{project.name} - cost {'by category' if self.mode.get() == 'category' else 'by item'}  (total {money(total)})"
        c.create_text(20, 20, text=title, anchor="w", fill=self.theme.text, font=("Segoe UI", 12, "bold"))
        left, right, y0 = 190, 190, 50
        slot = min(52, (h - y0 - 15) / len(items))
        bar_h = slot * 0.62
        span = max(50, w - left - right)
        for i, (name, value) in enumerate(items):
            y = y0 + i * slot
            c.create_text(left - 10, y + bar_h / 2, text=name[:24], anchor="e", fill=self.theme.text, font=("Segoe UI", 10))
            c.create_rectangle(left, y, left + span * value / top, y + bar_h, fill=PALETTE[i % len(PALETTE)], outline="")
            c.create_text(left + span * value / top + 8, y + bar_h / 2, anchor="w", fill=self.theme.text,
                          font=("Segoe UI", 10), text=f"{money(value)}  ({value / total * 100:.1f}%)")
