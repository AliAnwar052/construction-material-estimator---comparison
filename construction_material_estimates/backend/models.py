"""Domain classes: SupplierOffer, Material (+ BulkDiscountMaterial), User, Project and friends."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from backend.errors import DuplicateError, NotFoundError, ValidationError
from backend.utils import now_str, parse_float, require_text, validate_phone

CATEGORIES = ["Masonry", "Cement & Concrete", "Steel", "Aggregates", "Finishing"]
MATERIAL_FIELDS = ["name", "category", "unit", "per_sqft", "low_stock", "tiers",
                   "supplier", "phone", "price", "stock"]


@dataclass
class SupplierOffer:
    """One supplier's price, stock and phone number for one material."""
    supplier: str
    phone: str
    price: float
    stock: float

    @classmethod
    def create(cls, supplier, phone, price, stock) -> "SupplierOffer":
        return cls(require_text(supplier, "Supplier name", 60), validate_phone(phone),
                   parse_float(price, "Price", minimum=0.01), parse_float(stock, "Stock", minimum=0))


class Material:
    """A material with several supplier offers. Subclasses change how price depends on quantity."""
    kind = "Standard"

    def __init__(self, name, category, unit, per_sqft, low_stock_level=100, offers=None):
        self.name = require_text(name, "Material name", 60)
        self.category = require_text(category, "Category", 40)
        self.unit = require_text(unit, "Unit", 15)
        self.per_sqft = parse_float(per_sqft, "Quantity per sq ft", minimum=0.0001)
        self.low_stock_level = parse_float(low_stock_level, "Low stock level", minimum=0)
        self.offers: list[SupplierOffer] = list(offers or [])

    @classmethod
    def create(cls, name, category, unit, per_sqft, low_stock_level=100, tiers_text="") -> "Material":
        if str(tiers_text or "").strip():
            tiers = BulkDiscountMaterial.parse_tiers(tiers_text)
            return BulkDiscountMaterial(name, category, unit, per_sqft, low_stock_level, tiers=tiers)
        return Material(name, category, unit, per_sqft, low_stock_level)

    # ---- pricing -------------------------------------------------------
    @property
    def tiers(self) -> list:
        return []

    @property
    def tiers_text(self) -> str:
        return ";".join(f"{q:g}:{p:g}" for q, p in self.tiers)

    def discount_percent(self, quantity: float) -> float:
        return 0.0

    def unit_price(self, offer: SupplierOffer, quantity: float) -> float:
        return round(offer.price * (1 - self.discount_percent(quantity) / 100), 2)

    def quantity_needed(self, area, wastage_pct) -> int:
        area = parse_float(area, "Area", minimum=0.01)
        wastage = parse_float(wastage_pct, "Wastage %", minimum=0, maximum=100)
        return math.ceil(round(area * self.per_sqft * (1 + wastage / 100), 6))

    # ---- offers --------------------------------------------------------
    def find_offer(self, supplier: str):
        key = str(supplier).strip().lower()
        return next((o for o in self.offers if o.supplier.lower() == key), None)

    def get_offer(self, supplier: str) -> SupplierOffer:
        offer = self.find_offer(supplier)
        if offer is None:
            raise NotFoundError(f"Supplier '{supplier}' does not supply {self.name}.")
        return offer

    def add_offer(self, offer: SupplierOffer) -> None:
        if self.find_offer(offer.supplier):
            raise DuplicateError(f"{offer.supplier} already supplies {self.name}.")
        self.offers.append(offer)

    def remove_offer(self, supplier: str) -> None:
        self.offers.remove(self.get_offer(supplier))

    def total_stock(self) -> float:
        return sum(o.stock for o in self.offers)

    def cheapest_price(self) -> float:
        return min((o.price for o in self.offers), default=0.0)

    def low_offers(self) -> list:
        return [o for o in self.offers if o.stock <= self.low_stock_level]

    def matches(self, text: str) -> bool:
        text = text.strip().lower()
        return (not text or text in self.name.lower()
                or any(text in o.supplier.lower() for o in self.offers))

    def to_rows(self) -> list:
        base = {"name": self.name, "category": self.category, "unit": self.unit,
                "per_sqft": self.per_sqft, "low_stock": self.low_stock_level, "tiers": self.tiers_text}
        if not self.offers:
            return [{**base, "supplier": "", "phone": "", "price": "", "stock": ""}]
        return [{**base, "supplier": o.supplier, "phone": o.phone, "price": o.price, "stock": o.stock}
                for o in self.offers]


class BulkDiscountMaterial(Material):
    """Price drops when you buy more: tiers are (min_quantity, discount_percent)."""
    kind = "Bulk discount"

    def __init__(self, name, category, unit, per_sqft, low_stock_level=100, offers=None, tiers=None):
        super().__init__(name, category, unit, per_sqft, low_stock_level, offers)
        self._tiers = sorted(tiers or [])

    @property
    def tiers(self) -> list:
        return self._tiers

    @staticmethod
    def parse_tiers(text: str) -> list:
        tiers = []
        for part in str(text).split(";"):
            if not part.strip():
                continue
            if ":" not in part:
                raise ValidationError("Bulk tiers look like 500:5;1000:10 (min quantity : discount %).")
            qty, pct = part.split(":", 1)
            tiers.append((parse_float(qty, "Tier quantity", minimum=1),
                          parse_float(pct, "Tier discount %", minimum=0, maximum=90)))
        return sorted(tiers)

    def discount_percent(self, quantity: float) -> float:
        best = 0.0
        for min_qty, pct in self._tiers:
            if quantity >= min_qty:
                best = pct
        return best


@dataclass
class User:
    username: str
    full_name: str
    salt: str
    password_hash: str
    created: str = field(default_factory=now_str)

    FIELDS = ["username", "full_name", "salt", "password_hash", "created"]

    def to_row(self) -> dict:
        return {k: getattr(self, k) for k in self.FIELDS}

    @classmethod
    def from_row(cls, row: dict) -> "User":
        return cls(row["username"], row.get("full_name") or row["username"], row["salt"],
                   row["password_hash"], row.get("created") or now_str())


@dataclass
class ClientInfo:
    name: str = ""
    phone: str = ""
    address: str = ""
    site: str = ""

    @classmethod
    def create(cls, name, phone, address, site) -> "ClientInfo":
        return cls(str(name).strip(), validate_phone(phone, required=False),
                   str(address).strip(), str(site).strip())

    def is_empty(self) -> bool:
        return not any((self.name, self.phone, self.address, self.site))

    def to_dict(self) -> dict:
        return dict(name=self.name, phone=self.phone, address=self.address, site=self.site)

    @classmethod
    def from_dict(cls, data: dict) -> "ClientInfo":
        return cls(**{k: str(data.get(k, "")) for k in ("name", "phone", "address", "site")})


@dataclass
class ProjectLine:
    material: str
    category: str
    unit: str
    supplier: str
    phone: str
    quantity: float
    unit_price: float
    discount_pct: float = 0.0

    @property
    def total(self) -> float:
        return round(self.quantity * self.unit_price, 2)

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, d: dict) -> "ProjectLine":
        return cls(d["material"], d.get("category", ""), d.get("unit", ""), d["supplier"],
                   d.get("phone", ""), float(d["quantity"]), float(d["unit_price"]),
                   float(d.get("discount_pct", 0)))


class Project:
    """A user's estimate: lines + budget, labour %, tax %, bill discount % and client details."""

    def __init__(self, name, owner, budget=0, labour_pct=0, tax_pct=0, discount_pct=0,
                 client=None, lines=None, created=None, updated=None):
        self.name = require_text(name, "Project name", 60)
        self.owner = owner
        self.client = client or ClientInfo()
        self.lines: list[ProjectLine] = list(lines or [])
        self.created = created or now_str()
        self.updated = updated or self.created
        self.set_terms(budget, labour_pct, tax_pct, discount_pct, touch=False)

    def touch(self) -> None:
        self.updated = now_str()

    def set_terms(self, budget, labour_pct, tax_pct, discount_pct, touch=True) -> None:
        self.budget = parse_float(budget, "Budget", minimum=0)
        self.labour_pct = parse_float(labour_pct, "Labour %", minimum=0, maximum=100)
        self.tax_pct = parse_float(tax_pct, "Tax %", minimum=0, maximum=100)
        self.discount_pct = parse_float(discount_pct, "Discount %", minimum=0, maximum=100)
        if touch:
            self.touch()

    # ---- lines ---------------------------------------------------------
    def add_line(self, line: ProjectLine) -> None:
        self.lines.append(line)
        self.touch()

    def remove_line(self, index: int) -> ProjectLine:
        if not 0 <= index < len(self.lines):
            raise NotFoundError("That line does not exist.")
        self.touch()
        return self.lines.pop(index)

    def undo_last(self) -> ProjectLine:
        if not self.lines:
            raise NotFoundError("There is nothing to undo.")
        return self.remove_line(len(self.lines) - 1)

    def clear(self) -> int:
        count = len(self.lines)
        self.lines.clear()
        self.touch()
        return count

    # ---- money ---------------------------------------------------------
    @property
    def materials_total(self) -> float:
        return round(sum(line.total for line in self.lines), 2)

    @property
    def labour_cost(self) -> float:
        return round(self.materials_total * self.labour_pct / 100, 2)

    @property
    def subtotal(self) -> float:
        return round(self.materials_total + self.labour_cost, 2)

    @property
    def discount_amount(self) -> float:
        return round(self.subtotal * self.discount_pct / 100, 2)

    @property
    def tax_amount(self) -> float:
        return round((self.subtotal - self.discount_amount) * self.tax_pct / 100, 2)

    @property
    def grand_total(self) -> float:
        return round(self.subtotal - self.discount_amount + self.tax_amount, 2)

    def budget_status(self):
        """Returns (within_budget or None, text)."""
        if self.budget <= 0:
            return None, "No budget set"
        diff = round(self.budget - self.grand_total, 2)
        if diff >= 0:
            return True, f"Within budget (Rs {diff:,.2f} left)"
        return False, f"OVER budget by Rs {-diff:,.2f}"

    def category_summary(self) -> dict:
        out: dict = {}
        for line in self.lines:
            out[line.category] = round(out.get(line.category, 0) + line.total, 2)
        return out

    def item_summary(self) -> dict:
        out: dict = {}
        for line in self.lines:
            out[line.material] = round(out.get(line.material, 0) + line.total, 2)
        return out

    # ---- saving --------------------------------------------------------
    def to_dict(self) -> dict:
        return dict(name=self.name, owner=self.owner, budget=self.budget, labour_pct=self.labour_pct,
                    tax_pct=self.tax_pct, discount_pct=self.discount_pct, client=self.client.to_dict(),
                    lines=[l.to_dict() for l in self.lines], created=self.created, updated=self.updated)

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        return cls(d["name"], d["owner"], d.get("budget", 0), d.get("labour_pct", 0), d.get("tax_pct", 0),
                   d.get("discount_pct", 0), ClientInfo.from_dict(d.get("client", {})),
                   [ProjectLine.from_dict(x) for x in d.get("lines", [])], d.get("created"), d.get("updated"))


@dataclass
class ActivityEntry:
    time: str
    user: str
    action: str
