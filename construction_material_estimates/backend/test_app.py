"""Unit tests. Run from the project folder:  python -m unittest backend.test_app -v"""
import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.catalog import Catalog, default_materials  # noqa: E402
from backend.context import AppContext  # noqa: E402
from backend.errors import (AuthError, DuplicateError, NotFoundError, StockError, ValidationError)  # noqa: E402
from backend.models import BulkDiscountMaterial, Material, Project, ProjectLine, SupplierOffer  # noqa: E402
from backend.report import MiniPdf  # noqa: E402
from backend.utils import hash_password, validate_phone, verify_password  # noqa: E402


def make_material(stock_a=1000, stock_b=100):
    m = Material.create("Cement", "Cement & Concrete", "bag", 0.4, 10)
    m.add_offer(SupplierOffer.create("A Store", "0300-1111111", 1200, stock_a))
    m.add_offer(SupplierOffer.create("B Store", "0300-2222222", 1100, stock_b))
    return m


class BaseCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.ctx = AppContext(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def login(self, name="ali"):
        self.ctx.accounts.signup(name, "secret1", "secret1", "Ali Khan")
        self.ctx.accounts.login(name, "secret1")


class TestValidation(unittest.TestCase):
    def test_phone_ok(self):
        self.assertEqual(validate_phone("0300-1234567"), "0300-1234567")

    def test_phone_bad(self):
        for bad in ("abc", "123", "", "0300-12x4567"):
            with self.assertRaises(ValidationError):
                validate_phone(bad)

    def test_password_hash(self):
        salt, digest = hash_password("hello1")
        self.assertTrue(verify_password("hello1", salt, digest))
        self.assertFalse(verify_password("hello2", salt, digest))
        self.assertNotIn("hello1", digest)

    def test_offer_needs_phone_and_price(self):
        with self.assertRaises(ValidationError):
            SupplierOffer.create("X", "", 10, 5)
        with self.assertRaises(ValidationError):
            SupplierOffer.create("X", "0300-1234567", -1, 5)
        with self.assertRaises(ValidationError):
            SupplierOffer.create("X", "0300-1234567", 10, "lots")


class TestMaterials(unittest.TestCase):
    def test_quantity_rounds_up_with_wastage(self):
        m = make_material()
        self.assertEqual(m.quantity_needed(100, 0), 40)
        self.assertEqual(m.quantity_needed(100, 10), 44)
        self.assertEqual(m.quantity_needed(101, 0), 41)

    def test_bad_area(self):
        with self.assertRaises(ValidationError):
            make_material().quantity_needed(0, 5)
        with self.assertRaises(ValidationError):
            make_material().quantity_needed("x", 5)

    def test_duplicate_offer(self):
        with self.assertRaises(DuplicateError):
            make_material().add_offer(SupplierOffer.create("a store", "0300-1111111", 1, 1))

    def test_bulk_tiers(self):
        m = Material.create("Bulk Steel", "Steel", "kg", 1, 10, "1000:4;5000:8")
        self.assertIsInstance(m, BulkDiscountMaterial)
        self.assertEqual(m.discount_percent(999), 0)
        self.assertEqual(m.discount_percent(1000), 4)
        self.assertEqual(m.discount_percent(6000), 8)
        offer = SupplierOffer.create("S", "0300-1234567", 100, 99999)
        self.assertEqual(m.unit_price(offer, 5000), 92.0)

    def test_bad_tiers(self):
        with self.assertRaises(ValidationError):
            Material.create("X", "Y", "kg", 1, 1, "oops")

    def test_default_catalog_has_11(self):
        mats = default_materials()
        self.assertEqual(len(mats), 11)
        self.assertEqual(sum(isinstance(m, BulkDiscountMaterial) for m in mats), 3)
        self.assertTrue(all(o.phone for m in mats for o in m.offers))


class TestCatalog(unittest.TestCase):
    def setUp(self):
        self.cat = Catalog(default_materials())

    def test_search_by_name_and_supplier(self):
        self.assertEqual([m.name for m in self.cat.query("fire")], ["Fire Brick"])
        self.assertIn("Cement", [m.name for m in self.cat.query("askari")])

    def test_filter_and_sort(self):
        self.assertTrue(all(m.category == "Steel" for m in self.cat.query(category="Steel")))
        top = self.cat.query(sort="price", descending=True)[0]
        self.assertEqual(top.name, "Paint")
        prices = [m.cheapest_price() for m in self.cat.query(sort="price")]
        self.assertEqual(prices, sorted(prices))

    def test_bad_sort(self):
        with self.assertRaises(ValidationError):
            self.cat.query(sort="colour")

    def test_update_and_delete(self):
        self.cat.update_offer("Cement", "Askari Dealer", price=1300, stock=5)
        offer = self.cat.get("cement").get_offer("askari dealer")
        self.assertEqual((offer.price, offer.stock), (1300, 5))
        self.cat.delete_offer("Cement", "Askari Dealer")
        with self.assertRaises(NotFoundError):
            self.cat.get("Cement").get_offer("Askari Dealer")
        self.cat.delete_material("Tile")
        with self.assertRaises(NotFoundError):
            self.cat.get("Tile")

    def test_update_rejects_bad_values(self):
        with self.assertRaises(ValidationError):
            self.cat.update_offer("Cement", "Askari Dealer", price=-5)

    def test_low_stock_alerts(self):
        alerts = {(m.name, o.supplier) for m, o in self.cat.low_stock_alerts()}
        self.assertIn(("Brick", "Punjab Bricks"), alerts)
        self.assertNotIn(("Brick", "Lahore Brick Kiln"), alerts)

    def test_supplier_directory_has_phones(self):
        directory = self.cat.supplier_directory()
        self.assertEqual(directory["Askari Dealer"]["phone"], "0300-5556677")
        self.assertIn("Cement", directory["Askari Dealer"]["materials"])

    def test_rows_roundtrip(self):
        rebuilt, errors = Catalog.from_rows(self.cat.to_rows())
        self.assertEqual(errors, [])
        self.assertEqual(len(rebuilt.materials), 11)
        self.assertEqual(rebuilt.get("Bulk Cement").tiers_text, "100:3;300:6")

    def test_bad_rows_are_reported(self):
        rows = self.cat.to_rows()[:2] + [{"name": "Zed", "category": "X", "unit": "u", "per_sqft": "1",
                                          "supplier": "S", "phone": "bad", "price": "5", "stock": "5"}]
        _, errors = Catalog.from_rows(rows)
        self.assertEqual(len(errors), 1)
        self.assertIn("Row 4", errors[0])

    def test_merge(self):
        other = Catalog()
        m = Material.create("Cement", "Cement & Concrete", "bag", 0.4, 50)
        m.add_offer(SupplierOffer.create("Askari Dealer", "0300-5556677", 999, 7))
        m.add_offer(SupplierOffer.create("New Dealer", "0300-0001112", 1000, 7))
        other.add_material(m)
        other.add_material(Material.create("Glass", "Finishing", "sqft", 0.1))
        result = self.cat.merge_from(other, overwrite=False)
        self.assertEqual((result["materials_added"], result["offers_added"], result["skipped"]), (1, 1, 1))
        self.assertNotEqual(self.cat.get("Cement").get_offer("Askari Dealer").price, 999)
        self.cat.merge_from(other, overwrite=True)
        self.assertEqual(self.cat.get("Cement").get_offer("Askari Dealer").price, 999)


class TestPlanner(BaseCase):
    def setUp(self):
        super().setUp()
        self.login()
        self.project = self.ctx.new_project("House", 500000, 10, 5, 0)
        self.cement = make_material(stock_a=1000, stock_b=30)

    def test_quotes_ranked_cheapest_first(self):
        est = self.ctx.planner.estimate(self.cement, 100, 0, self.project)
        self.assertEqual([q.supplier for q in est.quotes], ["B Store", "A Store"])
        self.assertEqual(est.quantity, 40)

    def test_cheapest_available_skips_short_stock(self):
        est = self.ctx.planner.estimate(self.cement, 100, 0, self.project)
        self.assertFalse(est.quotes[0].enough)
        self.assertEqual(est.cheapest_available().supplier, "A Store")
        line = self.ctx.planner.add_cheapest(self.project, self.cement, 100, 0)
        self.assertEqual((line.supplier, line.quantity, line.total), ("A Store", 40, 48000))

    def test_low_stock_flag(self):
        cement = make_material(stock_a=45, stock_b=1)
        est = self.ctx.planner.estimate(cement, 100, 0)
        a = next(q for q in est.quotes if q.supplier == "A Store")
        self.assertEqual(a.status, "LOW STOCK")

    def test_no_supplier_has_enough(self):
        with self.assertRaises(StockError):
            self.ctx.planner.add_cheapest(self.project, make_material(10, 10), 100, 0)

    def test_add_quote_rejects_short_supplier(self):
        est = self.ctx.planner.estimate(self.cement, 100, 0, self.project)
        with self.assertRaises(StockError):
            self.ctx.planner.add_quote(self.project, est, "B Store")

    def test_smart_buy_splits(self):
        plan = self.ctx.planner.smart_buy(self.cement, 40, self.project)
        self.assertEqual([(a.supplier, a.quantity) for a in plan.allocations], [("B Store", 30), ("A Store", 10)])
        self.assertEqual(plan.shortfall, 0)
        self.assertEqual(plan.total, 30 * 1100 + 10 * 1200)
        self.ctx.planner.apply_smart_buy(self.project, plan)
        self.assertEqual(len(self.project.lines), 2)

    def test_smart_buy_shortfall(self):
        plan = self.ctx.planner.smart_buy(make_material(10, 10), 50, self.project)
        self.assertEqual(plan.shortfall, 30)
        with self.assertRaises(StockError):
            self.ctx.planner.apply_smart_buy(self.project, plan)

    def test_project_reserves_stock(self):
        self.ctx.planner.add_cheapest(self.project, self.cement, 100, 0)  # takes 40 from A
        est = self.ctx.planner.estimate(self.cement, 100, 0, self.project)
        a = next(q for q in est.quotes if q.supplier == "A Store")
        self.assertEqual(a.available, 960)

    def test_conflict_check(self):
        self.ctx.catalog.delete_material("Cement")
        self.ctx.catalog.add_material(self.cement)
        self.ctx.planner.add_cheapest(self.project, self.cement, 100, 0)
        self.assertEqual(self.ctx.planner.stock_conflicts(self.project, self.ctx.catalog), [])
        self.ctx.catalog.update_offer("Cement", "A Store", stock=5)
        self.assertEqual(len(self.ctx.planner.stock_conflicts(self.project, self.ctx.catalog)), 1)
        self.ctx.catalog.delete_material("Cement")
        self.assertIn("no longer", self.ctx.planner.stock_conflicts(self.project, self.ctx.catalog)[0])


class TestProject(BaseCase):
    def setUp(self):
        super().setUp()
        self.login()

    def make(self):
        p = self.ctx.new_project("Villa", 100000, 10, 5, 10)
        p.add_line(ProjectLine("Cement", "Cement & Concrete", "bag", "A", "0300-1234567", 10, 1000))
        p.add_line(ProjectLine("Steel", "Steel", "kg", "B", "0300-7654321", 100, 100))
        return p

    def test_totals(self):
        p = self.make()
        self.assertEqual(p.materials_total, 20000)
        self.assertEqual(p.labour_cost, 2000)
        self.assertEqual(p.discount_amount, 2200)
        self.assertEqual(p.tax_amount, 990)
        self.assertEqual(p.grand_total, 20790)

    def test_budget_status(self):
        p = self.make()
        self.assertTrue(p.budget_status()[0])
        p.set_terms(10000, 10, 5, 10)
        self.assertFalse(p.budget_status()[0])
        p.set_terms(0, 10, 5, 10)
        self.assertIsNone(p.budget_status()[0])

    def test_bad_terms(self):
        p = self.make()
        for args in ((-1, 0, 0, 0), (0, 101, 0, 0), (0, 0, -2, 0), (0, 0, 0, 150), ("x", 0, 0, 0)):
            with self.assertRaises(ValidationError):
                p.set_terms(*args)

    def test_undo_remove_clear(self):
        p = self.make()
        self.assertEqual(p.undo_last().material, "Steel")
        self.assertEqual(p.remove_line(0).material, "Cement")
        with self.assertRaises(NotFoundError):
            p.undo_last()
        with self.assertRaises(NotFoundError):
            p.remove_line(5)
        p.add_line(ProjectLine("X", "Y", "u", "S", "0300-1234567", 1, 1))
        self.assertEqual(p.clear(), 1)

    def test_category_summary(self):
        self.assertEqual(self.make().category_summary(), {"Cement & Concrete": 10000, "Steel": 10000})

    def test_save_open_delete(self):
        p = self.make()
        self.ctx.set_client("Bilal", "0300-1234567", "Lahore", "Plot 5")
        self.ctx.save_project()
        self.assertEqual(self.ctx.project_names(), ["Villa"])
        self.ctx.project = None
        opened = self.ctx.open_project("Villa")
        self.assertEqual((len(opened.lines), opened.client.name, opened.grand_total), (2, "Bilal", 20790))
        self.ctx.delete_project("Villa")
        self.assertEqual(self.ctx.project_names(), [])
        with self.assertRaises(NotFoundError):
            self.ctx.open_project("Villa")

    def test_duplicate_project(self):
        self.make()
        with self.assertRaises(DuplicateError):
            self.ctx.new_project("villa")

    def test_projects_are_per_user(self):
        self.make()
        self.ctx.logout()
        self.login("sara")
        self.assertEqual(self.ctx.project_names(), [])

    def test_client_phone_validated(self):
        self.make()
        with self.assertRaises(ValidationError):
            self.ctx.set_client("A", "nope", "", "")


class TestAccounts(BaseCase):
    def test_signup_login_logout(self):
        self.login()
        self.assertEqual(self.ctx.user.username, "ali")
        self.ctx.logout()
        self.assertIsNone(self.ctx.user)

    def test_password_is_hashed_on_disk(self):
        self.login()
        text = (Path(self.tmp) / "users.csv").read_text()
        self.assertNotIn("secret1", text)

    def test_wrong_password_and_unknown_user(self):
        self.ctx.accounts.signup("ali", "secret1", "secret1")
        for u, p in (("ali", "nope123"), ("ghost", "secret1")):
            with self.assertRaises(AuthError):
                self.ctx.accounts.login(u, p)

    def test_signup_rules(self):
        self.ctx.accounts.signup("ali", "secret1", "secret1")
        with self.assertRaises(DuplicateError):
            self.ctx.accounts.signup("ALI", "secret1", "secret1")
        with self.assertRaises(ValidationError):
            self.ctx.accounts.signup("bob", "123", "123")
        with self.assertRaises(ValidationError):
            self.ctx.accounts.signup("bob", "secret1", "different")
        with self.assertRaises(ValidationError):
            self.ctx.accounts.signup("b!", "secret1", "secret1")

    def test_change_password(self):
        self.login()
        with self.assertRaises(AuthError):
            self.ctx.accounts.change_password("wrong", "newpass1", "newpass1")
        with self.assertRaises(ValidationError):
            self.ctx.accounts.change_password("secret1", "newpass1", "other")
        self.ctx.accounts.change_password("secret1", "newpass1", "newpass1")
        self.ctx.accounts.logout()
        with self.assertRaises(AuthError):
            self.ctx.accounts.login("ali", "secret1")
        self.ctx.accounts.login("ali", "newpass1")

    def test_activity_log(self):
        self.login()
        actions = [e.action for e in self.ctx.activity.recent(10, "ali")]
        self.assertIn("Logged in", actions)


class TestFiles(BaseCase):
    def setUp(self):
        super().setUp()
        self.login()
        self.p = self.ctx.new_project("Shop", 50000, 5, 5, 5)
        self.p.add_line(ProjectLine("Cement", "Cement & Concrete", "bag", "Askari Dealer", "0300-5556677", 10, 1250))
        self.ctx.set_client("Bilal", "0300-1234567", "Lahore", "Plot 5")

    def test_catalog_persists(self):
        self.ctx.catalog.update_offer("Cement", "Askari Dealer", price=1999)
        self.ctx.save_catalog()
        again = AppContext(self.tmp)
        self.assertEqual(again.catalog.get("Cement").get_offer("Askari Dealer").price, 1999)

    def test_catalog_export_import(self):
        out = Path(self.tmp) / "export.csv"
        self.ctx.export_catalog(out)
        self.ctx.catalog.delete_material("Tile")
        result = self.ctx.import_catalog(out)
        self.assertEqual(result["materials_added"], 1)
        self.assertTrue(self.ctx.catalog.exists("Tile"))

    def test_import_rejects_bad_files(self):
        bad = Path(self.tmp) / "bad.csv"
        bad.write_text("a,b\n1,2\n")
        with self.assertRaises(ValidationError):
            self.ctx.import_catalog(bad)
        empty = Path(self.tmp) / "empty.csv"
        empty.write_text("name\n")
        with self.assertRaises(ValidationError):
            self.ctx.import_catalog(empty)

    def test_bill_contains_client_phone_and_supplier_phone(self):
        text = self.ctx.reports.bill_text(self.p)
        for needle in ("Bilal", "0300-1234567", "Askari Dealer", "0300-5556677", "GRAND TOTAL"):
            self.assertIn(needle, text)

    def test_export_txt_csv_pdf(self):
        for kind in ("txt", "csv", "pdf"):
            path = Path(self.tmp) / f"bill.{kind}"
            getattr(self.ctx.reports, f"export_{kind}")(self.p, path)
            self.assertGreater(path.stat().st_size, 50)
        self.assertTrue((Path(self.tmp) / "bill.pdf").read_bytes().startswith(b"%PDF-1.4"))
        with open(Path(self.tmp) / "bill.csv", newline="") as f:
            self.assertTrue(any("Askari Dealer" in row for row in csv.reader(f)))

    def test_pdf_multi_page(self):
        pdf = MiniPdf([f"line {i}" for i in range(200)]).build()
        self.assertEqual(pdf.count(b"/Type /Page "), 3)

    def test_print_empty_bill_refused(self):
        self.p.clear()
        with self.assertRaises(ValidationError):
            self.ctx.reports.print_bill(self.p)

    def test_damaged_project_file(self):
        path = next((Path(self.tmp) / "projects").glob("*.json"))
        path.write_text("{not json")
        self.ctx.project = None
        from backend.errors import StorageError
        with self.assertRaises(StorageError):
            self.ctx.open_project("Shop")

    def test_dashboard_stats(self):
        s = self.ctx.reports.dashboard_stats(self.ctx.catalog, 1)
        self.assertEqual((s["materials"], s["projects"]), (11, 1))
        self.assertGreater(s["low_stock"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
