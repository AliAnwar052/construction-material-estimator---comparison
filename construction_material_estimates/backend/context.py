"""AppContext: wires repositories and services together. Both the GUI and the CLI use it."""
from backend.accounts import AccountManager
from backend.errors import AppError, DuplicateError, ValidationError
from backend.models import ClientInfo, Project
from backend.planner import Planner
from backend.report import ReportService
from backend.storage import (ActivityLog, CatalogRepository, DataPaths, ProjectRepository, UserRepository)
from backend.utils import DATA_DIR


class AppContext:
    def __init__(self, data_dir=None):
        self.paths = DataPaths(data_dir or DATA_DIR)
        self.paths.ensure()
        self.activity = ActivityLog(self.paths)
        self.users_repo = UserRepository(self.paths)
        self.catalog_repo = CatalogRepository(self.paths)
        self.project_repo = ProjectRepository(self.paths)
        self.catalog = self.catalog_repo.load()
        self.accounts = AccountManager(self.users_repo, self.activity)
        self.planner = Planner()
        self.reports = ReportService()
        self.project = None

    @property
    def user(self):
        return self.accounts.current

    def log(self, action: str) -> None:
        if self.user:
            self.activity.add(self.user.username, action)

    # ---- catalog -------------------------------------------------------
    def save_catalog(self) -> None:
        self.catalog_repo.save(self.catalog)

    def import_catalog(self, path, overwrite=False) -> dict:
        other, errors = self.catalog_repo.import_file(path)
        result = self.catalog.merge_from(other, overwrite)
        result["errors"] = errors
        self.save_catalog()
        self.log(f"Imported catalog ({result['materials_added']} new materials, "
                 f"{result['offers_added']} new offers, {result['offers_updated']} updated)")
        return result

    def export_catalog(self, path) -> None:
        self.catalog_repo.export_file(self.catalog, path)
        self.log("Exported catalog")

    # ---- projects ------------------------------------------------------
    def project_names(self) -> list:
        return self.project_repo.list_names(self.accounts.require_login().username)

    def new_project(self, name, budget=0, labour=0, tax=0, discount=0) -> Project:
        owner = self.accounts.require_login().username
        project = Project(name, owner, budget, labour, tax, discount)
        if self.project_repo.exists(owner, project.name):
            raise DuplicateError(f"You already have a project called '{project.name}'.")
        self.project_repo.save(project)
        self.project = project
        self.log(f"Created project '{project.name}'")
        return project

    def open_project(self, name) -> Project:
        self.autosave()
        self.project = self.project_repo.load(self.accounts.require_login().username, name)
        self.log(f"Opened project '{name}'")
        return self.project

    def save_project(self) -> None:
        if self.project is None:
            raise ValidationError("No project is open.")
        self.project_repo.save(self.project)
        self.log(f"Saved project '{self.project.name}'")

    def autosave(self) -> None:
        """Quiet save used when switching pages, logging out or closing."""
        if self.project is not None:
            try:
                self.project_repo.save(self.project)
            except AppError:
                pass

    def delete_project(self, name) -> None:
        self.project_repo.delete(self.accounts.require_login().username, name)
        if self.project is not None and self.project.name.lower() == str(name).lower():
            self.project = None
        self.log(f"Deleted project '{name}'")

    def set_client(self, name, phone, address, site) -> None:
        if self.project is None:
            raise ValidationError("No project is open.")
        self.project.client = ClientInfo.create(name, phone, address, site)
        self.project.touch()
        self.log("Updated client details")

    def logout(self) -> None:
        self.autosave()
        self.accounts.logout()
        self.project = None
