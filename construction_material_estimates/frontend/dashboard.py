"""Main window after login: sidebar navigation + Home page (stats, low-stock alerts)."""
from tkinter import messagebox, ttk

from frontend.themes import FormDialog, field, guarded, make_tree
from backend.utils import money, qty_text

NAV = [("home", "Home"), ("materials", "Materials & Suppliers"), ("estimate", "Estimate & Compare"),
       ("project", "Project & Bill"), ("chart", "Cost Charts"), ("activity", "Activity Log")]


class HomePage(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=16)
        ctx, theme = app.ctx, app.themes.theme
        stats = ctx.reports.dashboard_stats(ctx.catalog, len(ctx.project_names()))
        ttk.Label(self, text=f"Welcome, {ctx.user.full_name}", style="Title.TLabel").pack(anchor="w")
        ttk.Label(self, text="Dashboard", style="Muted.TLabel").pack(anchor="w")
        row = ttk.Frame(self)
        row.pack(fill="x", pady=12)
        cards = [("Materials", stats["materials"]), ("Suppliers", stats["suppliers"]),
                 ("Price offers", stats["offers"]), ("Low stock", stats["low_stock"]),
                 ("My projects", stats["projects"])]
        for i, (label, value) in enumerate(cards):
            card = ttk.Frame(row, style="Card.TFrame", padding=14)
            card.grid(row=0, column=i, sticky="nsew", padx=5)
            row.columnconfigure(i, weight=1)
            ttk.Label(card, text=str(value), style="CardBig.TLabel").pack()
            ttk.Label(card, text=label, style="CardMuted.TLabel").pack()
        if stats["cheapest"]:
            ttk.Label(self, text=f"Cheapest item: {stats['cheapest'][0]} ({money(stats['cheapest'][1])})    "
                                 f"Most expensive: {stats['priciest'][0]} ({money(stats['priciest'][1])})    "
                                 f"Average price: {money(stats['avg_price'])}").pack(anchor="w")
        project = ctx.project
        text = (f"Open project: {project.name} - {len(project.lines)} items, total {money(project.grand_total)} "
                f"({project.budget_status()[1]})") if project else "No project open. Go to 'Project & Bill' to start one."
        ttk.Label(self, text=text, style="Muted.TLabel").pack(anchor="w", pady=(4, 10))
        alerts = ctx.catalog.low_stock_alerts()
        ttk.Label(self, text=f"Low stock alerts ({len(alerts)})", style="Heading.TLabel").pack(anchor="w")
        frame, tree = make_tree(self, [("m", "Material", 160, "w"), ("s", "Supplier", 190, "w"),
                                       ("p", "Phone", 130, "w"), ("st", "Stock left", 90, "e"),
                                       ("lv", "Alert level", 90, "e")], theme, height=10)
        frame.pack(fill="both", expand=True, pady=6)
        for m, o in alerts:
            tree.insert("", "end", values=(m.name, o.supplier, o.phone, qty_text(o.stock), qty_text(m.low_stock_level)),
                        tags=("low",))
        if not alerts:
            ttk.Label(self, text="All stock levels are fine.", style="Good.TLabel").pack(anchor="w")


class DashboardFrame(ttk.Frame):
    def __init__(self, app, page="home"):
        super().__init__(app)
        self.app, self.page = app, None
        side = ttk.Frame(self, style="Side.TFrame", padding=(10, 14))
        side.pack(side="left", fill="y")
        logo = app.assets.get("logo.png", subsample=4)
        if logo:
            ttk.Label(side, image=logo, style="Side.TLabel").pack(pady=(0, 6))
        ttk.Label(side, text="Material Estimates", style="SideTitle.TLabel").pack()
        ttk.Label(side, text=f"Signed in as {app.ctx.user.username}", style="SideMuted.TLabel").pack(pady=(0, 16))
        for key, label in NAV:
            ttk.Button(side, text=label, style="Side.TButton", command=lambda k=key: self.show_page(k)).pack(fill="x", pady=2)
        ttk.Frame(side, style="Side.TFrame").pack(fill="y", expand=True)
        ttk.Button(side, text="Dark / Light mode", style="Side.TButton", command=app.toggle_theme).pack(fill="x", pady=2)
        ttk.Button(side, text="Change password", style="Side.TButton", command=self.change_password).pack(fill="x", pady=2)
        ttk.Button(side, text="Log out", style="Side.TButton", command=app.logout).pack(fill="x", pady=2)
        self.content = ttk.Frame(self)
        self.content.pack(side="left", fill="both", expand=True)
        self.show_page(page)

    def show_page(self, key):
        from frontend.activity import ActivityPage
        from frontend.chart import ChartPage
        from frontend.estimate import EstimatePage
        from frontend.materials import MaterialsPage
        from frontend.project import ProjectPage
        pages = {"home": HomePage, "materials": MaterialsPage, "estimate": EstimatePage,
                 "project": ProjectPage, "chart": ChartPage, "activity": ActivityPage}
        self.app.ctx.autosave()
        if self.page is not None:
            self.page.destroy()
        self.app.current_page = key
        self.page = pages[key](self.content, self.app)
        self.page.pack(fill="both", expand=True)

    def change_password(self):
        def submit(v):
            self.app.ctx.accounts.change_password(v["old"], v["new"], v["confirm"])
            messagebox.showinfo("Done", "Your password was changed.")
        FormDialog(self, "Change password", [field("old", "Current password", secret=True),
                                             field("new", "New password (6+ characters)", secret=True),
                                             field("confirm", "Confirm new password", secret=True)],
                   submit, "Change")
