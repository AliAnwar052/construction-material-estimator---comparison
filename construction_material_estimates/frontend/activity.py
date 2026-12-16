"""Activity log page."""
import tkinter as tk
from tkinter import ttk

from frontend.themes import make_tree


class ActivityPage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.ctx = app.ctx
        ttk.Label(self, text="Activity Log", style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=8)
        self.mine = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Only my activity", variable=self.mine, command=self.refresh).pack(side="left")
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left", padx=10)
        frame, self.tree = make_tree(self, [("t", "Time", 160, "w"), ("u", "User", 110, "w"),
                                            ("a", "Action", 620, "w")], app.themes.theme, height=20)
        frame.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for e in self.ctx.activity.recent(300, self.ctx.user.username if self.mine.get() else None):
            self.tree.insert("", "end", values=(e.time, e.user, e.action))
