"""Estimate page: quantity from area + wastage, ranked supplier quotes, cheapest pick, Smart Buy."""
import tkinter as tk
from tkinter import messagebox, ttk

from backend.errors import ValidationError
from backend.utils import money, qty_text
from frontend.themes import field, guarded, make_tree


class EstimatePage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=14)
        self.app, self.ctx, self.theme = app, app.ctx, app.themes.theme
        self.estimate = None
        ttk.Label(self, text="Estimate & Compare Suppliers", style="Title.TLabel").pack(anchor="w")
        project = self.ctx.project
        ttk.Label(self, text=f"Adding to project: {project.name}" if project else
                  "No project open - go to 'Project & Bill' and create or open one first.",
                  style="Muted.TLabel" if project else "Danger.TLabel").pack(anchor="w", pady=(0, 10))
        form = ttk.Frame(self)
        form.pack(fill="x")
        names = [m.name for m in self.ctx.catalog.query(sort="name")]
        self.material, self.area, self.wastage = tk.StringVar(), tk.StringVar(), tk.StringVar(value="5")
        ttk.Label(form, text="Material").grid(row=0, column=0, sticky="w")
        ttk.Combobox(form, textvariable=self.material, values=names, state="readonly", width=22).grid(row=1, column=0, padx=(0, 10))
        ttk.Label(form, text="Area (sq ft)").grid(row=0, column=1, sticky="w")
        ttk.Entry(form, textvariable=self.area, width=14).grid(row=1, column=1, padx=(0, 10))
        ttk.Label(form, text="Wastage %").grid(row=0, column=2, sticky="w")
        ttk.Entry(form, textvariable=self.wastage, width=10).grid(row=1, column=2, padx=(0, 10))
        ttk.Button(form, text="Calculate", style="Primary.TButton", command=self.calculate).grid(row=1, column=3)
        self.summary = ttk.Label(self, text="", style="Heading.TLabel")
        self.summary.pack(anchor="w", pady=10)
        frame, self.tree = make_tree(self, [
            ("r", "Rank", 50, "center"), ("s", "Supplier", 170, "w"), ("p", "Phone", 120, "w"),
            ("rate", "Rate (Rs)", 90, "e"), ("d", "Bulk disc %", 80, "e"), ("t", "Total cost", 110, "e"),
            ("l", "Stock available", 100, "e"), ("st", "Status", 140, "w")], self.theme, height=9)
        frame.pack(fill="both", expand=True)
        ttk.Label(self, text="Green = cheapest supplier with enough stock.   Orange = stock will run low.   "
                             "Red = not enough stock.", style="Muted.TLabel").pack(anchor="w", pady=4)
        row = ttk.Frame(self)
        row.pack(fill="x", pady=4)
        for text, cmd, style in (("Add cheapest available", self.add_cheapest, "Primary.TButton"),
                                 ("Add selected supplier", self.add_selected, "TButton"),
                                 ("Smart Buy (split order)", self.smart_buy, "TButton"),
                                 ("Copy supplier phone", self.copy_phone, "TButton"),
                                 ("Check stock conflicts", self.conflicts, "TButton")):
            ttk.Button(row, text=text, style=style, command=cmd).pack(side="left", padx=3)

    def need_project(self):
        if self.ctx.project is None:
            raise ValidationError("Open or create a project first (Project & Bill page).")
        return self.ctx.project

    def need_estimate(self):
        if self.estimate is None:
            raise ValidationError("Choose a material and press Calculate first.")
        return self.estimate

    @guarded
    def calculate(self):
        if not self.material.get():
            raise ValidationError("Choose a material.")
        material = self.ctx.catalog.get(self.material.get())
        self.estimate = self.ctx.planner.estimate(material, self.area.get(), self.wastage.get(), self.ctx.project)
        self.show()

    def show(self):
        est = self.estimate
        self.summary.configure(text=f"You need {qty_text(est.quantity)} {est.material.unit} of {est.material.name}"
                                    f"  ({est.area:g} sq ft, {est.wastage:g}% wastage)")
        self.tree.delete(*self.tree.get_children())
        best = est.cheapest_available()
        for i, q in enumerate(est.quotes, 1):
            tag = "low" if not q.enough else "warn" if q.low else "best" if q is best else ""
            self.tree.insert("", "end", iid=q.supplier, tags=(tag,) if tag else (), values=(
                i, q.supplier, q.phone, f"{q.unit_price:,.2f}", f"{q.discount_pct:g}", f"{q.total:,.2f}",
                qty_text(q.available), q.status))

    def added(self, action):
        self.ctx.log(action)
        self.ctx.autosave()
        self.calculate()  # refresh stock after the new reservation

    @guarded
    def add_cheapest(self):
        project, est = self.need_project(), self.need_estimate()
        line = self.ctx.planner.add_cheapest(project, est.material, est.area, est.wastage)
        self.added(f"Added {line.material} from {line.supplier}")
        messagebox.showinfo("Added", f"{qty_text(line.quantity)} {line.unit} of {line.material} from "
                                     f"{line.supplier} = {money(line.total)}\n\nCall them: {line.phone}")

    @guarded
    def add_selected(self):
        project, est = self.need_project(), self.need_estimate()
        sel = self.tree.selection()
        if not sel:
            raise ValidationError("Select a supplier row first.")
        est = self.ctx.planner.estimate(est.material, est.area, est.wastage, project)
        line = self.ctx.planner.add_quote(project, est, sel[0])
        self.added(f"Added {line.material} from {line.supplier}")

    @guarded
    def smart_buy(self):
        project, est = self.need_project(), self.need_estimate()
        plan = self.ctx.planner.smart_buy(est.material, est.quantity, project)
        lines = [f"{a.supplier}  ({a.phone}):  {qty_text(a.quantity)} x {a.unit_price:,.2f} = {money(a.total)}"
                 for a in plan.allocations]
        text = "\n".join(lines) + f"\n\nTotal: {money(plan.total)}"
        if plan.shortfall:
            text += f"\n\nWARNING: all suppliers together are short by {qty_text(plan.shortfall)} {est.material.unit}."
            messagebox.showwarning("Smart Buy", text)
            return
        if messagebox.askyesno("Smart Buy - split order", text + "\n\nAdd these lines to the project?"):
            self.ctx.planner.apply_smart_buy(project, plan)
            self.added(f"Smart Buy {est.material.name}")

    @guarded
    def copy_phone(self):
        sel = self.tree.selection()
        if not sel:
            raise ValidationError("Select a supplier row first.")
        phone = self.tree.item(sel[0], "values")[2]
        self.clipboard_clear()
        self.clipboard_append(phone)
        messagebox.showinfo("Copied", f"{sel[0]}: {phone}")

    @guarded
    def conflicts(self):
        problems = self.ctx.planner.stock_conflicts(self.need_project(), self.ctx.catalog)
        if problems:
            messagebox.showwarning("Stock conflicts", "\n".join(problems))
        else:
            messagebox.showinfo("Stock check", "No stock conflicts. Every line can be supplied.")
