"""Project page: create/open/save projects, budget & charges, client details, lines, totals, bill."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from backend.errors import ValidationError
from backend.utils import money, qty_text, slugify
from frontend.themes import FormDialog, field, guarded, make_tree


class ProjectPage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.app, self.ctx, self.theme = app, app.ctx, app.themes.theme
        ttk.Label(self, text="Project & Bill", style="Title.TLabel").pack(anchor="w")
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=8)
        self.chosen = tk.StringVar()
        self.names = ttk.Combobox(bar, textvariable=self.chosen, state="readonly", width=28)
        self.names.pack(side="left", padx=(0, 6))
        for text, cmd, style in (("Open", self.open, "TButton"), ("New project", self.new, "Primary.TButton"),
                                 ("Save", self.save, "TButton"), ("Delete", self.delete, "Danger.TButton")):
            ttk.Button(bar, text=text, style=style, command=cmd).pack(side="left", padx=3)
        self.title = ttk.Label(self, text="", style="Heading.TLabel")
        self.title.pack(anchor="w")

        terms = ttk.LabelFrame(self, text="Budget & charges", padding=8)
        terms.pack(fill="x", pady=8)
        self.t = {k: tk.StringVar() for k in ("budget", "labour", "tax", "discount")}
        for i, (key, label) in enumerate((("budget", "Budget (Rs)"), ("labour", "Labour %"),
                                          ("tax", "Tax %"), ("discount", "Bill discount %"))):
            ttk.Label(terms, text=label).grid(row=0, column=i * 2, padx=(0, 4))
            ttk.Entry(terms, textvariable=self.t[key], width=12).grid(row=0, column=i * 2 + 1, padx=(0, 12))
        ttk.Button(terms, text="Apply", style="Primary.TButton", command=self.apply_terms).grid(row=0, column=8, padx=4)
        ttk.Button(terms, text="Client details...", command=self.client).grid(row=0, column=9, padx=4)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        frame, self.tree = make_tree(left, [
            ("n", "#", 35, "center"), ("m", "Material", 110, "w"), ("s", "Supplier", 130, "w"),
            ("p", "Phone", 110, "w"), ("q", "Qty", 70, "e"), ("u", "Unit", 45, "w"),
            ("r", "Rate", 80, "e"), ("d", "Disc%", 50, "e"), ("t", "Total", 95, "e")], self.theme, height=10)
        frame.pack(fill="both", expand=True)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=4)
        for text, cmd in (("Remove selected line", self.remove), ("Undo last line", self.undo), ("Clear all lines", self.clear)):
            ttk.Button(row, text=text, command=cmd).pack(side="left", padx=3)

        card = ttk.Frame(body, style="Card.TFrame", padding=12)
        card.pack(side="left", fill="y", padx=(12, 0))
        ttk.Label(card, text="Totals", style="Heading.TLabel", background=self.theme.surface).grid(row=0, column=0, columnspan=2, sticky="w")
        self.vals = {}
        for i, key in enumerate(("Materials", "Labour", "Subtotal", "Discount", "Tax", "GRAND TOTAL"), 1):
            ttk.Label(card, text=key, style="Card.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            self.vals[key] = ttk.Label(card, text="-", style="Card.TLabel")
            self.vals[key].grid(row=i, column=1, sticky="e", padx=(18, 0))
        self.budget_label = ttk.Label(card, text="", style="Card.TLabel", wraplength=210)
        self.budget_label.grid(row=8, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(card, text="Bill", style="Heading.TLabel", background=self.theme.surface).grid(row=9, column=0, sticky="w", pady=(14, 4))
        for r, (text, cmd) in enumerate((("Preview bill", self.preview), ("Save as TXT", lambda: self.export("txt")),
                                         ("Save as CSV", lambda: self.export("csv")), ("Save as PDF", lambda: self.export("pdf")),
                                         ("Print bill", self.print_bill)), 10):
            ttk.Button(card, text=text, command=cmd).grid(row=r, column=0, columnspan=2, sticky="ew", pady=2)
        self.refresh()

    # ---- helpers -------------------------------------------------------
    def need_project(self):
        if self.ctx.project is None:
            raise ValidationError("No project is open. Create a new one or open an existing project.")
        return self.ctx.project

    def refresh(self):
        self.names.configure(values=self.ctx.project_names())
        p = self.ctx.project
        self.tree.delete(*self.tree.get_children())
        if p is None:
            self.title.configure(text="No project open - create a new project or open one from the list.")
            for v in self.vals.values():
                v.configure(text="-")
            self.budget_label.configure(text="")
            for var in self.t.values():
                var.set("")
            return
        self.chosen.set(p.name)
        self.title.configure(text=f"Project: {p.name}" + (f"   |   Client: {p.client.name}" if p.client.name else ""))
        for k, var, val in (("budget", self.t["budget"], p.budget), ("labour", self.t["labour"], p.labour_pct),
                            ("tax", self.t["tax"], p.tax_pct), ("discount", self.t["discount"], p.discount_pct)):
            var.set(f"{val:g}")
        for i, l in enumerate(p.lines, 1):
            self.tree.insert("", "end", iid=str(i - 1), values=(i, l.material, l.supplier, l.phone, qty_text(l.quantity),
                                                                l.unit, f"{l.unit_price:,.2f}", f"{l.discount_pct:g}", f"{l.total:,.2f}"))
        for key, val in (("Materials", p.materials_total), ("Labour", p.labour_cost), ("Subtotal", p.subtotal),
                         ("Discount", -p.discount_amount), ("Tax", p.tax_amount), ("GRAND TOTAL", p.grand_total)):
            self.vals[key].configure(text=money(val))
        ok, text = p.budget_status()
        self.budget_label.configure(text=text, foreground=self.theme.muted if ok is None else
                                    self.theme.success if ok else self.theme.danger)

    # ---- project actions -----------------------------------------------
    @guarded
    def new(self):
        def submit(v):
            self.ctx.new_project(v["name"], v["budget"], v["labour"], v["tax"], v["discount"])
            self.refresh()
        FormDialog(self, "New project", [field("name", "Project name"), field("budget", "Budget (Rs, 0 = none)", "0"),
                                         field("labour", "Labour %", "0"), field("tax", "Tax %", "0"),
                                         field("discount", "Bill discount %", "0")], submit, "Create")

    @guarded
    def open(self):
        if not self.chosen.get():
            raise ValidationError("Choose a project from the list.")
        self.ctx.open_project(self.chosen.get())
        self.refresh()

    @guarded
    def save(self):
        self.need_project()
        self.ctx.save_project()
        messagebox.showinfo("Saved", "Project saved.")

    @guarded
    def delete(self):
        name = self.chosen.get()
        if not name:
            raise ValidationError("Choose a project from the list.")
        if messagebox.askyesno("Delete project", f"Delete '{name}' permanently?"):
            self.ctx.delete_project(name)
            self.chosen.set("")
            self.refresh()

    @guarded
    def apply_terms(self):
        p = self.need_project()
        p.set_terms(self.t["budget"].get(), self.t["labour"].get(), self.t["tax"].get(), self.t["discount"].get())
        self.ctx.autosave()
        self.refresh()

    @guarded
    def client(self):
        c = self.need_project().client

        def submit(v):
            self.ctx.set_client(v["name"], v["phone"], v["address"], v["site"])
            self.ctx.autosave()
            self.refresh()
        FormDialog(self, "Client details (printed on the bill)", [
            field("name", "Client name", c.name), field("phone", "Client phone", c.phone),
            field("address", "Client address", c.address), field("site", "Site address", c.site)], submit, "Save")

    # ---- lines ---------------------------------------------------------
    @guarded
    def remove(self):
        p = self.need_project()
        sel = self.tree.selection()
        if not sel:
            raise ValidationError("Select a line first.")
        p.remove_line(int(sel[0]))
        self.ctx.log("Removed a line")
        self.refresh()

    @guarded
    def undo(self):
        line = self.need_project().undo_last()
        self.ctx.log(f"Undo: removed {line.material} from {line.supplier}")
        self.refresh()

    @guarded
    def clear(self):
        p = self.need_project()
        if p.lines and messagebox.askyesno("Clear", f"Remove all {len(p.lines)} lines from this project?"):
            p.clear()
            self.ctx.log("Cleared all lines")
            self.refresh()

    # ---- bill ----------------------------------------------------------
    @guarded
    def preview(self):
        p = self.need_project()
        win = tk.Toplevel(self)
        win.title(f"Bill - {p.name}")
        win.geometry("760x640")
        win.configure(bg=self.theme.bg)
        tools = ttk.Frame(win, padding=6)
        tools.pack(fill="x")
        for text, cmd in (("Print", self.print_bill), ("Save PDF", lambda: self.export("pdf")),
                          ("Save TXT", lambda: self.export("txt")), ("Close", win.destroy)):
            ttk.Button(tools, text=text, command=cmd).pack(side="left", padx=3)
        text = tk.Text(win, font=("Courier New", 9), wrap="none", bg=self.theme.surface, fg=self.theme.text, relief="flat")
        text.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        text.insert("1.0", self.ctx.reports.bill_text(p))
        text.configure(state="disabled")

    @guarded
    def export(self, kind):
        p = self.need_project()
        path = filedialog.asksaveasfilename(title=f"Save bill as {kind.upper()}", defaultextension=f".{kind}",
                                            initialfile=f"{slugify(p.name)}_bill.{kind}",
                                            filetypes=[(f"{kind.upper()} file", f"*.{kind}")])
        if path:
            getattr(self.ctx.reports, f"export_{kind}")(p, path)
            self.ctx.log(f"Exported bill as {kind.upper()}")
            messagebox.showinfo("Saved", f"Bill saved to:\n{path}")

    @guarded
    def print_bill(self):
        self.ctx.reports.print_bill(self.need_project())
        self.ctx.log("Printed bill")
        messagebox.showinfo("Print", "The bill was sent to your printer.")
