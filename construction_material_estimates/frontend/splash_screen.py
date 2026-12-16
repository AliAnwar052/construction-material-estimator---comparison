"""Splash screen: background picture, logo and a progress bar while the app loads."""
import tkinter as tk
from tkinter import messagebox, ttk


class SplashScreen(tk.Frame):
    STEPS = [("Starting up...", 15), ("Loading material catalog...", 45),
             ("Checking user accounts...", 75), ("Ready!", 100)]

    def __init__(self, app, on_done):
        super().__init__(app)
        self.app, self.on_done, self.step = app, on_done, 0
        self.canvas = tk.Canvas(self, highlightthickness=0, bg="#121e3c")
        self.canvas.pack(fill="both", expand=True)
        self.background = app.assets.get("splash_background.png")
        self.logo = app.assets.get("logo.png")
        self.progress = ttk.Progressbar(self.canvas, length=360, mode="determinate", maximum=100)
        self.status = "Starting up..."
        self.canvas.bind("<Configure>", self.draw)
        self.after(300, self.tick)

    def draw(self, _event=None):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if self.background:
            for x in range(0, w, self.background.width()):
                for y in range(0, h, self.background.height()):
                    c.create_image(x, y, image=self.background, anchor="nw")
        cx = w // 2
        if self.logo:
            c.create_image(cx, h // 2 - 120, image=self.logo)
        c.create_text(cx, h // 2 - 10, text="Construction Material Estimates", fill="white",
                      font=("Segoe UI", 26, "bold"))
        c.create_text(cx, h // 2 + 28, text="& Cost Comparison", fill="#9fc0ff", font=("Segoe UI", 15))
        c.create_window(cx, h // 2 + 85, window=self.progress)
        c.create_text(cx, h // 2 + 115, text=self.status, fill="#cfd9ee", font=("Segoe UI", 10))

    def tick(self):
        text, value = self.STEPS[self.step]
        self.status = text
        self.progress["value"] = value
        self.draw()
        try:
            if self.step == 1:
                self.app.load_context()          # real work: read catalog + data files
        except Exception as exc:                 # data folder problem etc.
            messagebox.showerror("Could not start", str(getattr(exc, "message", exc)))
            self.app.destroy()
            return
        self.step += 1
        if self.step < len(self.STEPS):
            self.after(450, self.tick)
        else:
            self.after(400, self.on_done)
