"""Estimates and supplier comparison: ranking, cheapest pick, Smart Buy and stock conflicts."""
from dataclasses import dataclass

from backend.errors import NotFoundError, StockError
from backend.models import Material, Project, ProjectLine
from backend.utils import parse_float, qty_text


@dataclass
class Quote:
    supplier: str
    phone: str
    unit_price: float
    discount_pct: float
    total: float
    available: float   # stock minus what this project already uses
    needed: float
    low_level: float

    @property
    def enough(self) -> bool:
        return self.available >= self.needed

    @property
    def low(self) -> bool:
        return self.enough and (self.available - self.needed) <= self.low_level

    @property
    def status(self) -> str:
        if not self.enough:
            return "NOT ENOUGH STOCK"
        return "LOW STOCK" if self.low else "OK"


@dataclass
class Estimate:
    material: Material
    area: float
    wastage: float
    quantity: int
    quotes: list

    def cheapest_available(self):
        return next((q for q in self.quotes if q.enough), None)


@dataclass
class Allocation:
    supplier: str
    phone: str
    quantity: float
    unit_price: float
    discount_pct: float

    @property
    def total(self) -> float:
        return round(self.quantity * self.unit_price, 2)


@dataclass
class SmartBuyPlan:
    material: Material
    quantity: float
    allocations: list
    shortfall: float

    @property
    def total(self) -> float:
        return round(sum(a.total for a in self.allocations), 2)


class Planner:
    @staticmethod
    def reserved(project, material: str, supplier: str) -> float:
        if project is None:
            return 0.0
        return sum(l.quantity for l in project.lines
                   if l.material.lower() == material.lower() and l.supplier.lower() == supplier.lower())

    def estimate(self, material: Material, area, wastage_pct, project=None) -> Estimate:
        qty = material.quantity_needed(area, wastage_pct)
        quotes = []
        for offer in material.offers:
            available = max(0.0, offer.stock - self.reserved(project, material.name, offer.supplier))
            unit = material.unit_price(offer, qty)
            quotes.append(Quote(offer.supplier, offer.phone, unit, material.discount_percent(qty),
                                round(unit * qty, 2), available, qty, material.low_stock_level))
        quotes.sort(key=lambda q: (q.total, q.supplier.lower()))
        return Estimate(material, parse_float(area, "Area"), parse_float(wastage_pct, "Wastage"), qty, quotes)

    @staticmethod
    def _line(material: Material, supplier, phone, qty, unit_price, discount) -> ProjectLine:
        return ProjectLine(material.name, material.category, material.unit, supplier, phone,
                           qty, unit_price, discount)

    def add_quote(self, project: Project, estimate: Estimate, supplier: str) -> ProjectLine:
        quote = next((q for q in estimate.quotes if q.supplier.lower() == supplier.lower()), None)
        if quote is None:
            raise NotFoundError(f"No quote from {supplier}.")
        if not quote.enough:
            raise StockError(f"{quote.supplier} has only {qty_text(quote.available)} "
                             f"{estimate.material.unit} available, but {qty_text(quote.needed)} are needed.")
        line = self._line(estimate.material, quote.supplier, quote.phone, quote.needed,
                          quote.unit_price, quote.discount_pct)
        project.add_line(line)
        return line

    def add_cheapest(self, project: Project, material: Material, area, wastage_pct) -> ProjectLine:
        estimate = self.estimate(material, area, wastage_pct, project)
        best = estimate.cheapest_available()
        if best is None:
            raise StockError(f"No single supplier has {qty_text(estimate.quantity)} {material.unit} "
                             f"of {material.name}. Try Smart Buy to split the order.")
        return self.add_quote(project, estimate, best.supplier)

    def smart_buy(self, material: Material, quantity, project=None) -> SmartBuyPlan:
        quantity = parse_float(quantity, "Quantity", minimum=1)
        candidates = []
        for offer in material.offers:
            available = offer.stock - self.reserved(project, material.name, offer.supplier)
            if available > 0:
                candidates.append((material.unit_price(offer, quantity), offer.supplier.lower(), offer, available))
        candidates.sort(key=lambda c: (c[0], c[1]))
        remaining, allocations = quantity, []
        for _, _, offer, available in candidates:
            if remaining <= 0:
                break
            take = min(available, remaining)
            allocations.append(Allocation(offer.supplier, offer.phone, take,
                                          material.unit_price(offer, take), material.discount_percent(take)))
            remaining -= take
        return SmartBuyPlan(material, quantity, allocations, max(0.0, remaining))

    def apply_smart_buy(self, project: Project, plan: SmartBuyPlan) -> list:
        if plan.shortfall > 0:
            raise StockError(f"All suppliers together are short by {qty_text(plan.shortfall)} "
                             f"{plan.material.unit} of {plan.material.name}.")
        lines = [self._line(plan.material, a.supplier, a.phone, a.quantity, a.unit_price, a.discount_pct)
                 for a in plan.allocations]
        for line in lines:
            project.add_line(line)
        return lines

    def stock_conflicts(self, project: Project, catalog) -> list:
        """Messages for every (material, supplier) where the project needs more than the stock."""
        needed: dict = {}
        for line in project.lines:
            key = (line.material, line.supplier)
            needed[key] = needed.get(key, 0) + line.quantity
        problems = []
        for (material, supplier), qty in needed.items():
            try:
                stock = catalog.get(material).get_offer(supplier).stock
            except NotFoundError:
                problems.append(f"{material} from {supplier}: no longer in the catalog.")
                continue
            if qty > stock:
                problems.append(f"{material} from {supplier}: project needs {qty_text(qty)} "
                                f"but only {qty_text(stock)} in stock.")
        return problems
