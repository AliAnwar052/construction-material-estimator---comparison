"""Catalog: the collection of materials with search, filter, sort and low-stock logic."""
from backend.errors import AppError, DuplicateError, NotFoundError, ValidationError
from backend.models import BulkDiscountMaterial, Material, SupplierOffer
from backend.utils import parse_float


class Catalog:
    SORTS = {
        "name": lambda m: m.name.lower(),
        "price": lambda m: m.cheapest_price(),
        "stock": lambda m: m.total_stock(),
        "category": lambda m: (m.category.lower(), m.name.lower()),
    }

    def __init__(self, materials=None):
        self._items: dict[str, Material] = {}
        for material in materials or []:
            self.add_material(material)

    @staticmethod
    def _key(name) -> str:
        return str(name).strip().lower()

    @property
    def materials(self) -> list:
        return list(self._items.values())

    def exists(self, name) -> bool:
        return self._key(name) in self._items

    def get(self, name) -> Material:
        try:
            return self._items[self._key(name)]
        except KeyError:
            raise NotFoundError(f"Material '{name}' was not found.") from None

    # ---- materials -----------------------------------------------------
    def add_material(self, material: Material) -> None:
        if self.exists(material.name):
            raise DuplicateError(f"Material '{material.name}' already exists.")
        self._items[self._key(material.name)] = material

    def delete_material(self, name) -> None:
        self.get(name)
        del self._items[self._key(name)]

    # ---- offers --------------------------------------------------------
    def add_offer(self, name, offer: SupplierOffer) -> None:
        self.get(name).add_offer(offer)

    def update_offer(self, name, supplier, price=None, stock=None, phone=None) -> SupplierOffer:
        from backend.utils import validate_phone
        offer = self.get(name).get_offer(supplier)
        new_price = offer.price if price is None else parse_float(price, "Price", minimum=0.01)
        new_stock = offer.stock if stock is None else parse_float(stock, "Stock", minimum=0)
        new_phone = offer.phone if phone is None else validate_phone(phone)
        offer.price, offer.stock, offer.phone = new_price, new_stock, new_phone
        return offer

    def delete_offer(self, name, supplier) -> None:
        self.get(name).remove_offer(supplier)

    # ---- queries -------------------------------------------------------
    def categories(self) -> list:
        return sorted({m.category for m in self._items.values()})

    def query(self, text="", category="All", sort="name", descending=False) -> list:
        if sort not in self.SORTS:
            raise ValidationError("Sort must be one of: " + ", ".join(self.SORTS))
        items = [m for m in self._items.values() if m.matches(text)
                 and (category in ("", "All") or m.category == category)]
        return sorted(items, key=self.SORTS[sort], reverse=descending)

    def low_stock_alerts(self) -> list:
        """List of (material, offer) whose stock is at or below the material's alert level."""
        alerts = [(m, o) for m in self._items.values() for o in m.low_offers()]
        return sorted(alerts, key=lambda pair: pair[1].stock)

    def supplier_directory(self) -> dict:
        """supplier name -> {'phone': ..., 'materials': [...]} so the buyer can call them."""
        out: dict = {}
        for m in self._items.values():
            for o in m.offers:
                entry = out.setdefault(o.supplier, {"phone": o.phone, "materials": []})
                entry["materials"].append(m.name)
        return dict(sorted(out.items(), key=lambda kv: kv[0].lower()))

    # ---- rows (CSV) ----------------------------------------------------
    def to_rows(self) -> list:
        return [row for m in sorted(self._items.values(), key=self.SORTS["name"]) for row in m.to_rows()]

    @classmethod
    def from_rows(cls, rows):
        """Build a catalog from CSV rows. Bad rows are skipped and reported. Returns (catalog, errors)."""
        catalog, errors = cls(), []
        for number, row in enumerate(rows, start=2):
            try:
                name = (row.get("name") or "").strip()
                if not catalog.exists(name):
                    catalog.add_material(Material.create(
                        name, row.get("category"), row.get("unit"), row.get("per_sqft"),
                        row.get("low_stock") or 100, row.get("tiers") or ""))
                if (row.get("supplier") or "").strip():
                    catalog.add_offer(name, SupplierOffer.create(
                        row.get("supplier"), row.get("phone"), row.get("price"), row.get("stock")))
            except AppError as exc:
                errors.append(f"Row {number}: {exc.message}")
        return catalog, errors

    def merge_from(self, other: "Catalog", overwrite: bool = False) -> dict:
        """Merge another catalog into this one. Returns counts of what happened."""
        result = {"materials_added": 0, "offers_added": 0, "offers_updated": 0, "skipped": 0}
        for material in other.materials:
            if not self.exists(material.name):
                self.add_material(material)
                result["materials_added"] += 1
                continue
            mine = self.get(material.name)
            for offer in material.offers:
                existing = mine.find_offer(offer.supplier)
                if existing is None:
                    mine.add_offer(offer)
                    result["offers_added"] += 1
                elif overwrite:
                    existing.price, existing.stock, existing.phone = offer.price, offer.stock, offer.phone
                    result["offers_updated"] += 1
                else:
                    result["skipped"] += 1
        return result


def default_materials() -> list:
    """The 11 starter materials (8 standard + 3 bulk-discount), each with several suppliers."""
    def mat(name, cat, unit, per, low, offers, tiers=""):
        m = Material.create(name, cat, unit, per, low, tiers)
        for s, ph, pr, st in offers:
            m.add_offer(SupplierOffer.create(s, ph, pr, st))
        return m

    return [
        mat("Brick", "Masonry", "pcs", 11, 500, [("Lahore Brick Kiln", "0300-1112233", 22, 20000),
            ("Punjab Bricks", "0321-4445566", 21, 400), ("Al-Noor Traders", "0333-7778899", 24, 15000)]),
        mat("Fire Brick", "Masonry", "pcs", 11, 200, [("Gujrat Refractories", "0301-2223344", 85, 5000),
            ("Fire Cast Co", "0345-9990011", 90, 150)]),
        mat("Cement", "Cement & Concrete", "bag", 0.4, 50, [("Askari Dealer", "0300-5556677", 1250, 800),
            ("Fauji Cement Point", "0322-1230987", 1235, 40), ("Bestway Store", "0311-6667788", 1270, 1500)]),
        mat("Steel", "Steel", "kg", 1.2, 300, [("Ittefaq Steel", "0302-3334455", 290, 12000),
            ("Mughal Steel Depot", "0333-8889900", 295, 9000), ("Amreli Rods", "0346-1112200", 288, 250)]),
        mat("Sand", "Aggregates", "cft", 0.6, 200, [("Ravi Sand Supply", "0300-9998877", 65, 6000),
            ("Chenab Sand", "0315-4443322", 62, 180)]),
        mat("Gravel", "Aggregates", "cft", 0.9, 200, [("Margalla Crush", "0321-7776655", 110, 9000),
            ("Sargodha Stone", "0334-5551122", 105, 7000)]),
        mat("Paint", "Finishing", "ltr", 0.02, 20, [("Berger Paints Shop", "0300-4445500", 1400, 400),
            ("Diamond Colors", "0345-2221100", 1350, 15), ("Dulux Point", "0312-6660011", 1500, 300)]),
        mat("Tile", "Finishing", "sqft", 1.05, 100, [("Tile Palace", "0301-8887766", 180, 3000),
            ("Rako Tiles", "0322-3332211", 195, 2500)]),
        mat("Bulk Brick", "Masonry", "pcs", 11, 1000, [("Lahore Brick Kiln", "0300-1112233", 20, 90000),
            ("Bhatta Union", "0333-1239870", 19.5, 60000)], "5000:5;10000:10"),
        mat("Bulk Cement", "Cement & Concrete", "bag", 0.4, 100, [("Askari Dealer", "0300-5556677", 1230, 4000),
            ("Bestway Store", "0311-6667788", 1245, 90)], "100:3;300:6"),
        mat("Bulk Steel", "Steel", "kg", 1.2, 500, [("Ittefaq Steel", "0302-3334455", 285, 50000),
            ("Mughal Steel Depot", "0333-8889900", 287, 30000)], "1000:4;5000:8"),
    ]
