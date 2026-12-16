"""Sign-up screen."""
import tkinter as tk
from tkinter import messagebox, ttk

from frontend.themes import guarded


class SignupFrame(ttk.Frame):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        card = ttk.Frame(self, style="Card.TFrame", padding=30)
        card.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(card, text="Create account", style="Title.TLabel", background=app.themes.theme.surface).pack(pady=(0, 4))
        ttk.Label(card, text="Username: 3-20 letters, digits or _   |   Password: 6+ characters",
                  style="CardMuted.TLabel").pack(pady=(0, 12))
        self.vars = {}
        for key, label, secret in (("name", "Full name", False), ("user", "Username", False),
                                   ("pw", "Password", True), ("pw2", "Confirm password", True)):
            ttk.Label(card, text=label, style="Card.TLabel").pack(anchor="w")
            self.vars[key] = tk.StringVar()
            ttk.Entry(card, textvariable=self.vars[key], show="*" if secret else "", width=34).pack(pady=(2, 8))
        ttk.Button(card, text="Sign up", style="Primary.TButton", command=self.submit).pack(fill="x", pady=(8, 6))
        ttk.Button(card, text="Back to login", command=app.show_login).pack(fill="x")
        self.bind_all("<Return>", lambda _e: self.submit() if self.winfo_exists() else None)

    @guarded
    def submit(self):
        v = {k: x.get() for k, x in self.vars.items()}
        self.app.ctx.accounts.signup(v["user"], v["pw"], v["pw2"], v["name"])
        messagebox.showinfo("Account created", "Your account is ready. Please log in.")
        self.unbind_all("<Return>")
        self.app.show_login()
