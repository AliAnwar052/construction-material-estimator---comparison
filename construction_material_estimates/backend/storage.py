"""File handling: CSV for users/catalog/activity, JSON for projects. Writes are atomic."""
import csv
import json
import os
from pathlib import Path

from backend.catalog import Catalog, default_materials
from backend.errors import DuplicateError, NotFoundError, StorageError, ValidationError
from backend.models import ActivityEntry, MATERIAL_FIELDS, Project, User
from backend.utils import DATA_DIR, now_str, slugify


class DataPaths:
    """All data file locations in one place (tests point this at a temp folder)."""

    def __init__(self, root=DATA_DIR):
        self.root = Path(root)
        self.users = self.root / "users.csv"
        self.materials = self.root / "materials.csv"
        self.activity = self.root / "activity.csv"
        self.projects = self.root / "projects"

    def ensure(self) -> None:
        try:
            self.projects.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot create data folder: {exc}") from exc


class CsvFile:
    def __init__(self, path: Path, fields: list):
        self.path, self.fields = Path(path), fields

    def read(self) -> list:
        if not self.path.exists():
            return []
        try:
            with open(self.path, newline="", encoding="utf-8-sig") as handle:
                return list(csv.DictReader(handle))
        except (OSError, csv.Error, UnicodeDecodeError) as exc:
            raise StorageError(f"Could not read {self.path.name}: {exc}") from exc

    def write(self, rows: list) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            with open(tmp, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(rows)
            os.replace(tmp, self.path)
        except OSError as exc:
            raise StorageError(f"Could not save {self.path.name}: {exc}") from exc

    def append(self, row: dict) -> None:
        is_new = not self.path.exists()
        try:
            with open(self.path, "a", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=self.fields, extrasaction="ignore")
                if is_new:
                    writer.writeheader()
                writer.writerow(row)
        except OSError as exc:
            raise StorageError(f"Could not write {self.path.name}: {exc}") from exc


class UserRepository:
    def __init__(self, paths: DataPaths):
        self.file = CsvFile(paths.users, User.FIELDS)

    def all(self) -> list:
        users = []
        for row in self.file.read():
            try:
                users.append(User.from_row(row))
            except KeyError:
                continue
        return users

    def find(self, username):
        return next((u for u in self.all() if u.username == username), None)

    def add(self, user: User) -> None:
        if self.find(user.username):
            raise DuplicateError("That username is already taken.")
        self.file.append(user.to_row())

    def update(self, user: User) -> None:
        users = [user if u.username == user.username else u for u in self.all()]
        self.file.write([u.to_row() for u in users])


class CatalogRepository:
    def __init__(self, paths: DataPaths):
        self.file = CsvFile(paths.materials, MATERIAL_FIELDS)
        self.last_errors: list = []

    def load(self) -> Catalog:
        if not self.file.path.exists():
            catalog = Catalog(default_materials())
            self.save(catalog)
            return catalog
        catalog, self.last_errors = Catalog.from_rows(self.file.read())
        return catalog

    def save(self, catalog: Catalog) -> None:
        self.file.write(catalog.to_rows())

    def import_file(self, path):
        """Read a catalog from any CSV file. Returns (catalog, errors)."""
        rows = CsvFile(path, MATERIAL_FIELDS).read()
        if not rows:
            raise ValidationError("That CSV file has no rows.")
        needed = {"name", "category", "unit", "per_sqft", "supplier", "phone", "price", "stock"}
        missing = needed - set(rows[0].keys())
        if missing:
            raise ValidationError("CSV is missing columns: " + ", ".join(sorted(missing)))
        return Catalog.from_rows(rows)

    def export_file(self, catalog: Catalog, path) -> None:
        CsvFile(path, MATERIAL_FIELDS).write(catalog.to_rows())


class ProjectRepository:
    def __init__(self, paths: DataPaths):
        self.folder = paths.projects

    def _path(self, owner, name) -> Path:
        return self.folder / f"{slugify(owner)}__{slugify(name)}.json"

    def exists(self, owner, name) -> bool:
        return self._path(owner, name).exists()

    def save(self, project: Project) -> None:
        path = self._path(project.owner, project.name)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(project.to_dict(), indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as exc:
            raise StorageError(f"Could not save project: {exc}") from exc

    def load(self, owner, name) -> Project:
        path = self._path(owner, name)
        if not path.exists():
            raise NotFoundError(f"Project '{name}' was not found.")
        try:
            return Project.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError) as exc:
            raise StorageError(f"Project file is damaged: {exc}") from exc

    def delete(self, owner, name) -> None:
        path = self._path(owner, name)
        if not path.exists():
            raise NotFoundError(f"Project '{name}' was not found.")
        try:
            path.unlink()
        except OSError as exc:
            raise StorageError(f"Could not delete project: {exc}") from exc

    def list_names(self, owner) -> list:
        names = []
        for path in sorted(self.folder.glob(f"{slugify(owner)}__*.json")):
            try:
                names.append(json.loads(path.read_text(encoding="utf-8"))["name"])
            except (OSError, ValueError, KeyError):
                continue
        return names

    def count(self) -> int:
        return len(list(self.folder.glob("*.json")))


class ActivityLog:
    FIELDS = ["time", "user", "action"]

    def __init__(self, paths: DataPaths):
        self.file = CsvFile(paths.activity, self.FIELDS)

    def add(self, user: str, action: str) -> None:
        try:
            self.file.append({"time": now_str(), "user": user, "action": action})
        except StorageError:
            pass  # logging must never break the app

    def recent(self, limit: int = 200, user: str = None) -> list:
        try:
            rows = self.file.read()
        except StorageError:
            return []
        entries = [ActivityEntry(r.get("time", ""), r.get("user", ""), r.get("action", "")) for r in rows]
        if user:
            entries = [e for e in entries if e.user == user]
        return list(reversed(entries))[:limit]
