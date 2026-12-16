"""Bill text, TXT / CSV / PDF export, printing, summaries and dashboard numbers."""
import csv
import os
import platform
import subprocess
import tempfile
from pathlib import Path

from backend.errors import AppError, StorageError, ValidationError
from backend.models import Project
from backend.utils import money, qty_text

WIDTH = 85


class MiniPdf:
    """Tiny PDF writer (plain monospaced text pages) so no extra library is needed."""
    PER_PAGE = 68

    def __init__(self, lines: list):
        self.lines = lines

    @staticmethod
    def _esc(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def build(self) -> bytes:
        pages = [self.lines[i:i + self.PER_PAGE] for i in range(0, len(self.lines), self.PER_PAGE)] or [[]]
        kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
                f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
        for i, page in enumerate(pages):
            objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                         f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>").encode())
            stream = ["BT", "/F1 9 Tf", "11 TL", "40 800 Td"]
            stream += [f"({self._esc(line)}) Tj T*" for line in page]
            stream.append("ET")
            data = "\n".join(stream).encode("latin-1", "replace")
            objs.append(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream")
        out, offsets = bytearray(b"%PDF-1.4\n"), []
        for number, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


class ReportService:
    # ---- bill ----------------------------------------------------------
    def bill_text(self, project: Project) -> str:
        bar, thin = "=" * WIDTH, "-" * WIDTH
        out = [bar, "CONSTRUCTION MATERIAL ESTIMATE & BILL".center(WIDTH), bar,
               f"Project : {project.name}", f"Prepared by : {project.owner}      Date: {project.updated}"]
        if not project.client.is_empty():
            c = project.client
            out += [thin, "CLIENT DETAILS"]
            for label, value in (("Name", c.name), ("Phone", c.phone), ("Address", c.address), ("Site", c.site)):
                if value:
                    out.append(f"  {label:<8}: {value}")
        out += [thin, f"{'#':>3} {'Material':<16} {'Supplier':<16} {'Qty':>8} {'Unit':<6} {'Rate':>10} {'Disc%':>6} {'Total':>13}", thin]
        if not project.lines:
            out.append("  (no items yet)")
        for i, l in enumerate(project.lines, 1):
            out.append(f"{i:>3} {l.material[:16]:<16} {l.supplier[:16]:<16} {qty_text(l.quantity):>8} "
                       f"{l.unit[:6]:<6} {l.unit_price:>10,.2f} {l.discount_pct:>6g} {l.total:>13,.2f}")
        out.append(thin)
        rows = [("Materials total", project.materials_total),
                (f"Labour ({project.labour_pct:g}%)", project.labour_cost),
                ("Subtotal", project.subtotal),
                (f"Discount ({project.discount_pct:g}%)", -project.discount_amount),
                (f"Tax ({project.tax_pct:g}%)", project.tax_amount)]
        out += [f"{label:>60} {money(value):>24}" for label, value in rows]
        out += [thin, f"{'GRAND TOTAL':>60} {money(project.grand_total):>24}", thin,
                f"Budget status: {project.budget_status()[1]}"]
        contacts = self.supplier_contacts(project)
        if contacts:
            out += ["", "SUPPLIER CONTACTS"]
            out += [f"  {name:<24} {phone}" for name, phone in contacts]
        out.append(bar)
        return "\n".join(out)

    @staticmethod
    def supplier_contacts(project: Project) -> list:
        seen: dict = {}
        for line in project.lines:
            seen.setdefault(line.supplier, line.phone)
        return sorted(seen.items(), key=lambda kv: kv[0].lower())

    def category_summary_text(self, project: Project) -> str:
        data = project.category_summary()
        if not data:
            return "No items yet."
        total = sum(data.values()) or 1
        return "\n".join(f"{cat:<22} {money(v):>18}  {v / total * 100:5.1f}%"
                         for cat, v in sorted(data.items(), key=lambda kv: -kv[1]))

    # ---- export --------------------------------------------------------
    @staticmethod
    def _write(path, text=None, data=None):
        try:
            if data is not None:
                Path(path).write_bytes(data)
            else:
                Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Could not save file: {exc}") from exc

    def export_txt(self, project: Project, path) -> None:
        self._write(path, text=self.bill_text(project))

    def export_pdf(self, project: Project, path) -> None:
        self._write(path, data=MiniPdf(self.bill_text(project).splitlines()).build())

    def export_csv(self, project: Project, path) -> None:
        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                w = csv.writer(handle)
                w.writerow(["Project", project.name])
                if not project.client.is_empty():
                    w.writerow(["Client", project.client.name, project.client.phone,
                                project.client.address, project.client.site])
                w.writerow([])
                w.writerow(["#", "Material", "Category", "Supplier", "Supplier phone", "Quantity",
                            "Unit", "Rate", "Discount %", "Total"])
                for i, l in enumerate(project.lines, 1):
                    w.writerow([i, l.material, l.category, l.supplier, l.phone, l.quantity,
                                l.unit, l.unit_price, l.discount_pct, l.total])
                w.writerow([])
                for label, value in (("Materials total", project.materials_total),
                                     ("Labour", project.labour_cost), ("Subtotal", project.subtotal),
                                     ("Discount", -project.discount_amount), ("Tax", project.tax_amount),
                                     ("Grand total", project.grand_total)):
                    w.writerow([label, value])
        except OSError as exc:
            raise StorageError(f"Could not save file: {exc}") from exc

    def print_bill(self, project: Project) -> None:
        """Send the bill to the default printer (Windows / macOS / Linux)."""
        if not project.lines:
            raise ValidationError("The bill is empty - add some items first.")
        handle, name = tempfile.mkstemp(suffix=".txt", prefix="bill_")
        os.close(handle)
        self.export_txt(project, name)
        try:
            if platform.system() == "Windows":
                os.startfile(name, "print")  # type: ignore[attr-defined]
            else:
                subprocess.run(["lp", name], check=True, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError, AttributeError) as exc:
            raise AppError("No printer could be reached. Save the bill as PDF instead and print it from there.") from exc

    # ---- numbers for dashboard / charts ---------------------------------
    @staticmethod
    def dashboard_stats(catalog, project_count: int) -> dict:
        materials = catalog.materials
        priced = [(m.name, m.cheapest_price()) for m in materials if m.offers]
        return {
            "materials": len(materials),
            "suppliers": len(catalog.supplier_directory()),
            "offers": sum(len(m.offers) for m in materials),
            "low_stock": len(catalog.low_stock_alerts()),
            "categories": len(catalog.categories()),
            "projects": project_count,
            "cheapest": min(priced, key=lambda p: p[1]) if priced else None,
            "priciest": max(priced, key=lambda p: p[1]) if priced else None,
            "avg_price": round(sum(p for _, p in priced) / len(priced), 2) if priced else 0.0,
        }

    @staticmethod
    def category_costs(project: Project) -> dict:
        return project.category_summary()

    @staticmethod
    def item_costs(project: Project) -> dict:
        return project.item_summary()
