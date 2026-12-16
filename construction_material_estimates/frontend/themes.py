"""Light / dark themes plus small shared widgets (form dialog, tree helper, error guard)."""
import functools
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk

from backend.errors import AppError


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    surface: str
    sidebar: str
    primary: str
    primary_fg: str
    text: str
    muted: str
    border: str
    danger: str
    success: str
    warn: str
    select: str


LIGHT = Theme("light", "#f3f5f9", "#ffffff", "#1f2a44", "#2f6fed", "#ffffff", "#1b2333", "#6b7385",
              "#d6dbe6", "#d64545", "#1f9d55", "#c77700", "#dbe7ff")
DARK = Theme("dark", "#11151f", "#1b2130", "#0b0f18", "#4a86ff", "#ffffff", "#e8ecf5", "#9aa3b8",
             "#2d3548", "#ff6b6b", "#3ecf83", "#ffb020", "#2a3a5e")


class ThemeManager:
    def __init__(self):
        self.theme = LIGHT

    def toggle(self) -> None:
        self.theme = DARK if self.theme is LIGHT else LIGHT

    def apply(self, root: tk.Misc) -> None:
        t = self.theme
        style = ttk.Style(root)
        style.theme_use("clam")
        root.configure(bg=t.bg)
        root.option_add("*TCombobox*Listbox.background", t.surface)
        root.option_add("*TCombobox*Listbox.foreground", t.text)
        root.option_add("*TCombobox*Listbox.selectBackground", t.primary)
        font = ("Segoe UI", 10)
        style.configure(".", background=t.bg, foreground=t.text, font=font, bordercolor=t.border,
                        lightcolor=t.border, darkcolor=t.border, troughcolor=t.border, focuscolor=t.bg)
        style.configure("TFrame", background=t.bg)
        style.configure("Card.TFrame", background=t.surface, relief="solid", borderwidth=1)
        style.configure("Side.TFrame", background=t.sidebar)
        style.configure("TLabel", background=t.bg, foreground=t.text)
        style.configure("Card.TLabel", background=t.surface)
        style.configure("CardBig.TLabel", background=t.surface, font=("Segoe UI", 22, "bold"), foreground=t.primary)
        style.configure("CardMuted.TLabel", background=t.surface, foreground=t.muted)
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("Heading.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Muted.TLabel", foreground=t.muted)
        style.configure("Danger.TLabel", foreground=t.danger, font=("Segoe UI", 10, "bold"))
        style.configure("Good.TLabel", foreground=t.success, font=("Segoe UI", 10, "bold"))
        style.configure("Side.TLabel", background=t.sidebar, foreground="#ffffff")
        style.configure("SideTitle.TLabel", background=t.sidebar, foreground="#ffffff", font=("Segoe UI", 13, "bold"))
        style.configure("SideMuted.TLabel", background=t.sidebar, foreground="#9fb0d0")
        style.configure("TButton", background=t.surface, foreground=t.text, padding=(10, 6), borderwidth=1)
        style.map("TButton", background=[("active", t.select)])
        style.configure("Primary.TButton", background=t.primary, foreground=t.primary_fg, borderwidth=0)
        style.map("Primary.TButton", background=[("active", t.primary)])
        style.configure("Danger.TButton", background=t.danger, foreground="#ffffff", borderwidth=0)
        style.map("Danger.TButton", background=[("active", t.danger)])
        style.configure("Side.TButton", background=t.sidebar, foreground="#ffffff", anchor="w", padding=(12, 8), borderwidth=0)
        style.map("Side.TButton", background=[("active", t.primary)])
        for widget in ("TEntry", "TCombobox", "TSpinbox"):
            style.configure(widget, fieldbackground=t.surface, foreground=t.text, padding=4)
        style.configure("TCheckbutton", background=t.bg, foreground=t.text)
        style.configure("TRadiobutton", background=t.bg, foreground=t.text)
        style.configure("Treeview", background=t.surface, fieldbackground=t.surface, foreground=t.text, rowheight=26)
        style.map("Treeview", background=[("selected", t.select)], foreground=[("selected", t.text)])
        style.configure("Treeview.Heading", background=t.border, foreground=t.text, font=("Segoe UI", 10, "bold"), padding=5)
        style.configure("TNotebook", background=t.bg, borderwidth=0)
        style.configure("TNotebook.Tab", background=t.border, foreground=t.text, padding=(14, 6))
        style.map("TNotebook.Tab", background=[("selected", t.surface)])
        style.configure("Horizontal.TProgressbar", background=t.primary, troughcolor=t.border, thickness=10)
        style.configure("TLabelframe", background=t.bg, bordercolor=t.border)
        style.configure("TLabelframe.Label", background=t.bg, foreground=t.text, font=("Segoe UI", 10, "bold"))


def guarded(fn):
    """Decorator for button handlers: show expected errors in a friendly message box."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except AppError as exc:
            messagebox.showerror("Please check", exc.message)
    return wrapper


def make_tree(parent, columns, theme: Theme, height=14, selectmode="browse"):
    """columns: list of (id, heading, width, anchor). Returns (frame, tree)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", height=height, selectmode=selectmode)
    for cid, heading, width, anchor in columns:
        tree.heading(cid, text=heading)
        tree.column(cid, width=width, anchor=anchor, stretch=True)
    ybar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    xbar = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
    tree.grid(row=0, column=0, sticky="nsew")
    ybar.grid(row=0, column=1, sticky="ns")
    xbar.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree.tag_configure("low", foreground=theme.danger)
    tree.tag_configure("warn", foreground=theme.warn)
    tree.tag_configure("best", foreground=theme.success)
    return frame, tree


def field(key, label, default="", options=None, editable=False, secret=False, hint=""):
    return dict(key=key, label=label, default=default, options=options, editable=editable, secret=secret, hint=hint)


class FormDialog(tk.Toplevel):
    """Generic pop-up form. on_submit(values) may raise AppError to keep the dialog open."""

    def __init__(self, parent, title, fields, on_submit, submit_text="Save"):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.configure(bg=ttk.Style().lookup("TFrame", "background"))
        self.on_submit, self.vars = on_submit, {}
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        first = None
        row = 0
        for f in fields:
            ttk.Label(body, text=f["label"]).grid(row=row, column=0, sticky="w", pady=(8, 0))
            var = tk.StringVar(value=str(f["default"]))
            if f["options"]:
                widget = ttk.Combobox(body, textvariable=var, values=f["options"], width=34,
                                      state="normal" if f["editable"] else "readonly")
            else:
                widget = ttk.Entry(body, textvariable=var, width=36, show="*" if f["secret"] else "")
            widget.grid(row=row + 1, column=0, sticky="ew")
            row += 2
            if f["hint"]:
                ttk.Label(body, text=f["hint"], style="Muted.TLabel").grid(row=row, column=0, sticky="w")
                row += 1
            self.vars[f["key"]] = var
            first = first or widget
        buttons = ttk.Frame(body)
        buttons.grid(row=row, column=0, sticky="e", pady=(16, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=6)
        ttk.Button(buttons, text=submit_text, style="Primary.TButton", command=self.submit).pack(side="left")
        self.bind("<Return>", lambda _e: self.submit())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(100, lambda: self._ready(first))

    def _ready(self, first):
        try:
            self.grab_set()
            first.focus_set()
        except tk.TclError:
            pass

    def submit(self):
        values = {k: v.get() for k, v in self.vars.items()}
        try:
            self.on_submit(values)
        except AppError as exc:
            messagebox.showerror("Please check", exc.message, parent=self)
            return
        self.destroy()
