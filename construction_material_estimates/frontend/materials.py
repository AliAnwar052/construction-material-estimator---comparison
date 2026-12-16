"""Materials page: catalog table (search/filter/sort), edit offers, import/export, supplier phone book."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from backend.errors import ValidationError
from backend.models import CATEGORIES, Material, SupplierOffer
from backend.utils import qty_text
from frontend.themes import FormDialog, field, guarded, make_tree


class MaterialsPage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app, self.ctx, self.theme = app, app.ctx, app.themes.theme
        self.rows = {}
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)
        self.catalog_tab = ttk.Frame(notebook, padding=8)
        self.supplier_tab = ttk.Frame(notebook, padding=8)
        notebook.add(self.catalog_tab, text="Catalog")
        notebook.add(self.supplier_tab, text="Suppliers & phone numbers")
        self.build_catalog()
        self.build_suppliers()
        self.refresh()

    # ---- catalog tab ---------------------------------------------------
    def build_catalog(self):
        tab = self.catalog_tab
        bar = ttk.Frame(tab)
        bar.pack(fill="x")
        self.search, self.category = tk.StringVar(), tk.StringVar(value="All")
        self.sort, self.desc = tk.StringVar(value="name"), tk.BooleanVar()
        ttk.Label(bar, text="Search name / supplier").pack(side="left")
        ttk.Entry(bar, textvariable=self.search, width=22).pack(side="left", padx=6)
        ttk.Label(bar, text="Category").pack(side="left")
        self.cat_box = ttk.Combobox(bar, textvariable=self.category, state="readonly", width=18)
        self.cat_box.pack(side="left", padx=6)
        ttk.Label(bar, text="Sort").pack(side="left")
        ttk.Combobox(bar, textvariable=self.sort, state="readonly", width=10,
                     values=list(self.ctx.catalog.SORTS)).pack(side="left", padx=6)
        ttk.Checkbutton(bar, text="Descending", variable=self.desc, command=self.refresh).pack(side="left")
        for var in (self.search, self.category, self.sort):
            var.trace_add("write", lambda *_: self.refresh())
        frame, self.tree = make_tree(tab, [
            ("m", "Material", 120, "w"), ("c", "Category", 120, "w"), ("u", "Unit", 50, "w"),
            ("s", "Supplier", 160, "w"), ("p", "Phone", 115, "w"), ("pr", "Price (Rs)", 85, "e"),
            ("st", "Stock", 75, "e"), ("k", "Type", 90, "w"), ("a", "Alert", 60, "w")], self.theme, height=16)
        frame.pack(fill="both", expand=True, pady=8)
        self.note = ttk.Label(tab, text="", style="Muted.TLabel")
        self.note.pack(anchor="w")
        for r, buttons in enumerate([
            [("Add material", self.add_material), ("Add supplier to material", self.add_offer),
             ("Update price / stock / phone", self.update_offer), ("Copy supplier phone", self.copy_phone)],
            [("Delete supplier offer", self.delete_offer), ("Delete material", self.delete_material),
             ("Import CSV", self.import_csv), ("Export CSV", self.export_csv)]]):
            line = ttk.Frame(tab)
            line.pack(fill="x", pady=2)
            for text, cmd in buttons:
                ttk.Button(line, text=text, command=cmd).pack(side="left", padx=3)

    def refresh(self):
        catalog = self.ctx.catalog
        self.cat_box.configure(values=["All"] + catalog.categories())
        self.tree.delete(*self.tree.get_children())
        self.rows.clear()
        count = 0
        for m in catalog.query(self.search.get(), self.category.get(), self.sort.get(), self.desc.get()):
            for offer in (m.offers or [None]):
                iid = str(count)
                count += 1
                low = offer is not None and offer.stock <= m.low_stock_level
                self.rows[iid] = (m, offer)
                self.tree.insert("", "end", iid=iid, tags=("low",) if low else (), values=(
                    m.name, m.category, m.unit, offer.supplier if offer else "-", offer.phone if offer else "-",
                    f"{offer.price:,.2f}" if offer else "-", qty_text(offer.stock) if offer else "-",
                    m.kind, "LOW" if low else ""))
        self.refresh_suppliers()

    def selected(self, need_offer=True):
        sel = self.tree.selection()
        if not sel:
            raise ValidationError("Select a row in the table first.")
        material, offer = self.rows[sel[0]]
        if need_offer and offer is None:
            raise ValidationError("That material has no supplier yet - use 'Add supplier to material'.")
        return material, offer

    def saved(self, action):
        self.ctx.save_catalog()
        self.ctx.log(action)
        self.refresh()

    @guarded
    def add_material(self):
        def submit(v):
            material = Material.create(v["name"], v["category"], v["unit"], v["per"], v["low"], v["tiers"])
            material.add_offer(SupplierOffer.create(v["supplier"], v["phone"], v["price"], v["stock"]))
            self.ctx.catalog.add_material(material)
            self.saved(f"Added material {material.name}")
        FormDialog(self, "Add material", [
            field("name", "Material name"), field("category", "Category", CATEGORIES[0], CATEGORIES, editable=True),
            field("unit", "Unit (pcs, bag, kg, cft...)"), field("per", "Quantity needed per 1 sq ft", "1"),
            field("low", "Low stock alert level", "100"),
            field("tiers", "Bulk discount tiers (optional)", hint="Format: 500:5;1000:10  (min quantity : discount %)"),
            field("supplier", "First supplier name"), field("phone", "Supplier phone", hint="e.g. 0300-1234567"),
            field("price", "Price per unit (Rs)"), field("stock", "Stock available")], submit, "Add")

    @guarded
    def add_offer(self):
        material, _ = self.selected(need_offer=False)

        def submit(v):
            self.ctx.catalog.add_offer(material.name, SupplierOffer.create(v["supplier"], v["phone"], v["price"], v["stock"]))
            self.saved(f"Added supplier {v['supplier']} to {material.name}")
        FormDialog(self, f"Add supplier for {material.name}", [
            field("supplier", "Supplier name"), field("phone", "Supplier phone", hint="e.g. 0300-1234567"),
            field("price", "Price per unit (Rs)"), field("stock", "Stock available")], submit, "Add")

    @guarded
    def update_offer(self):
        material, offer = self.selected()

        def submit(v):
            self.ctx.catalog.update_offer(material.name, offer.supplier, v["price"], v["stock"], v["phone"])
            self.saved(f"Updated {material.name} / {offer.supplier}")
        FormDialog(self, f"Update {material.name} - {offer.supplier}", [
            field("price", "Price per unit (Rs)", offer.price), field("stock", "Stock", offer.stock),
            field("phone", "Supplier phone", offer.phone)], submit, "Update")

    @guarded
    def delete_offer(self):
        material, offer = self.selected()
        if messagebox.askyesno("Delete", f"Remove {offer.supplier} from {material.name}?"):
            self.ctx.catalog.delete_offer(material.name, offer.supplier)
            self.saved(f"Deleted offer {material.name} / {offer.supplier}")

    @guarded
    def delete_material(self):
        material, _ = self.selected(need_offer=False)
        if messagebox.askyesno("Delete", f"Delete '{material.name}' and all its suppliers?"):
            self.ctx.catalog.delete_material(material.name)
            self.saved(f"Deleted material {material.name}")

    @guarded
    def copy_phone(self):
        _, offer = self.selected()
        self.clipboard_clear()
        self.clipboard_append(offer.phone)
        self.note.configure(text=f"Copied {offer.supplier}'s number: {offer.phone}")

    @guarded
    def import_csv(self):
        path = filedialog.askopenfilename(title="Import catalog", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        overwrite = messagebox.askyesno("Import", "If a supplier already exists, overwrite its price, stock and phone?")
        result = self.ctx.import_catalog(path, overwrite)
        self.refresh()
        text = (f"New materials: {result['materials_added']}\nNew supplier offers: {result['offers_added']}\n"
                f"Updated: {result['offers_updated']}\nSkipped: {result['skipped']}")
        if result["errors"]:
            text += f"\n\n{len(result['errors'])} row(s) had problems:\n" + "\n".join(result["errors"][:8])
        messagebox.showinfo("Import finished", text)

    @guarded
    def export_csv(self):
        path = filedialog.asksaveasfilename(title="Export catalog", defaultextension=".csv",
                                            initialfile="catalog_export.csv", filetypes=[("CSV files", "*.csv")])
        if path:
            self.ctx.export_catalog(path)
            messagebox.showinfo("Exported", f"Catalog saved to:\n{path}")

    # ---- suppliers tab -------------------------------------------------
    def build_suppliers(self):
        tab = self.supplier_tab
        ttk.Label(tab, text="Call the supplier to confirm price and stock before you order.",
                  style="Muted.TLabel").pack(anchor="w")
        frame, self.sup_tree = make_tree(tab, [("s", "Supplier", 200, "w"), ("p", "Phone", 140, "w"),
                                               ("m", "Supplies", 520, "w")], self.theme, height=16)
        frame.pack(fill="both", expand=True, pady=8)
        ttk.Button(tab, text="Copy phone number", command=self.copy_supplier_phone).pack(anchor="w")

    def refresh_suppliers(self):
        self.sup_tree.delete(*self.sup_tree.get_children())
        for name, info in self.ctx.catalog.supplier_directory().items():
            self.sup_tree.insert("", "end", values=(name, info["phone"], ", ".join(info["materials"])))

    @guarded
    def copy_supplier_phone(self):
        sel = self.sup_tree.selection()
        if not sel:
            raise ValidationError("Select a supplier first.")
        name, phone, _ = self.sup_tree.item(sel[0], "values")
        self.clipboard_clear()
        self.clipboard_append(phone)
        messagebox.showinfo("Copied", f"{name}: {phone}")
