"""Start the desktop app:  python frontend/main.py   (or: python -m frontend.main)"""
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import tkinter as tk  # noqa: E402
from tkinter import messagebox  # noqa: E402

from backend.context import AppContext  # noqa: E402
from backend.errors import AppError  # noqa: E402
from frontend.assets import AssetLoader  # noqa: E402
from frontend.themes import ThemeManager  # noqa: E402


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Construction Material Estimates & Cost Comparison")
        self.geometry("1180x740")
        self.minsize(1020, 660)
        self.ctx = None
        self.themes = ThemeManager()
        self.assets = AssetLoader()
        self.current = None
        self.current_page = "home"
        self._rebuild = None
        self.themes.apply(self)
        self.report_callback_exception = self._on_error
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_splash()

    # ---- infrastructure ------------------------------------------------
    def load_context(self):
        self.ctx = AppContext()

    def _show(self, builder):
        if self.current is not None:
            self.current.destroy()
        self.unbind_all("<Return>")
        self._rebuild = builder
        self.current = builder()
        self.current.pack(fill="both", expand=True)

    def _on_error(self, exc_type, exc, tb):
        if isinstance(exc, AppError):
            messagebox.showerror("Please check", exc.message)
        else:
            traceback.print_exception(exc_type, exc, tb)
            messagebox.showerror("Unexpected error", f"Something went wrong:\n{exc}")

    # ---- screens -------------------------------------------------------
    def show_splash(self):
        from frontend.splash_screen import SplashScreen
        self._show(lambda: SplashScreen(self, self.show_login))

    def show_login(self):
        from frontend.login import LoginFrame
        self._show(lambda: LoginFrame(self))

    def show_signup(self):
        from frontend.signup import SignupFrame
        self._show(lambda: SignupFrame(self))

    def show_dashboard(self, page="home"):
        from frontend.dashboard import DashboardFrame
        self.current_page = page
        self._show(lambda: DashboardFrame(self, self.current_page))

    def toggle_theme(self):
        self.themes.toggle()
        self.themes.apply(self)
        if self._rebuild and self.current is not None:
            self._show(self._rebuild)

    def logout(self):
        self.ctx.logout()
        self.show_login()

    def on_close(self):
        if self.ctx is not None:
            self.ctx.autosave()
        self.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
