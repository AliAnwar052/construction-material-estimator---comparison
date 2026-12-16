"""Login screen."""
import tkinter as tk
from tkinter import ttk

from frontend.themes import guarded


class LoginFrame(ttk.Frame):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        card = ttk.Frame(self, style="Card.TFrame", padding=30)
        card.place(relx=0.5, rely=0.5, anchor="center")
        logo = app.assets.get("logo.png", subsample=3)
        if logo:
            ttk.Label(card, image=logo, style="Card.TLabel").pack()
        ttk.Label(card, text="Welcome back", style="Title.TLabel", background=app.themes.theme.surface).pack(pady=(6, 2))
        ttk.Label(card, text="Log in to your estimates", style="CardMuted.TLabel").pack(pady=(0, 14))
        self.user, self.password = tk.StringVar(), tk.StringVar()
        ttk.Label(card, text="Username", style="Card.TLabel").pack(anchor="w")
        entry = ttk.Entry(card, textvariable=self.user, width=32)
        entry.pack(pady=(2, 10))
        ttk.Label(card, text="Password", style="Card.TLabel").pack(anchor="w")
        self.pw_entry = ttk.Entry(card, textvariable=self.password, show="*", width=32)
        self.pw_entry.pack(pady=(2, 6))
        self.show = tk.BooleanVar()
        ttk.Checkbutton(card, text="Show password", variable=self.show, command=self.toggle_show).pack(anchor="w")
        ttk.Button(card, text="Log in", style="Primary.TButton", command=self.submit).pack(fill="x", pady=(14, 6))
        ttk.Button(card, text="Create a new account", command=app.show_signup).pack(fill="x")
        ttk.Button(card, text="Dark / Light mode", command=app.toggle_theme).pack(fill="x", pady=(6, 0))
        self.bind_all("<Return>", lambda _e: self.submit() if self.winfo_exists() else None)
        entry.focus_set()

    def toggle_show(self):
        self.pw_entry.configure(show="" if self.show.get() else "*")

    @guarded
    def submit(self):
        self.app.ctx.accounts.login(self.user.get(), self.password.get())
        self.unbind_all("<Return>")
        self.app.show_dashboard("home")
