# Construction Material Estimates and Cost Comparison

A desktop app (Tkinter) + terminal menu (CLI) written in pure Python with an object-oriented design.
No extra libraries are needed - only Python 3.9+ (Tkinter comes with the normal Windows/macOS installer;
on Ubuntu/Debian run `sudo apt install python3-tk`).

## Run

```bash
# from the project folder (construction_material_estimates/)
python frontend/main.py        # desktop app (splash -> login -> dashboard)
python backend/cli.py          # terminal menu
python -m unittest backend.test_app -v   # unit tests
```

The first run creates `splash/data/materials.csv` (11 starter materials, each with several suppliers
and their phone numbers). Create an account on the sign-up screen and log in.

## Folder structure

```
construction_material_estimates/
├── frontend/            # Tkinter screens
│   ├── main.py            App window, screen switching, theme toggle
│   ├── themes.py          Light/Dark themes + shared widgets (FormDialog, tree helper)
│   ├── assets.py          Image loader (creates the PNGs if missing)
│   ├── splash_screen.py   Splash with logo and progress bar
│   ├── login.py / signup.py
│   ├── dashboard.py       Sidebar + Home page (stats, low-stock alerts), change password
│   ├── materials.py       Catalog, search/filter/sort, edit, import/export, supplier phone book
│   ├── estimate.py        Quantity, supplier ranking, cheapest pick, Smart Buy, stock check
│   ├── project.py         Projects, budget/labour/tax/discount, client details, bill, print/PDF
│   ├── chart.py           Cost charts (by category / by item)
│   └── activity.py        Activity log
├── backend/             # all logic, no GUI code
│   ├── errors.py          Custom exceptions with clear messages
│   ├── utils.py           Validation, password hashing, formatting, paths
│   ├── models.py          SupplierOffer, Material, BulkDiscountMaterial, User, ClientInfo, ProjectLine, Project
│   ├── catalog.py         Catalog (search, filter, sort, low stock, supplier directory, merge)
│   ├── accounts.py        AccountManager (sign up, log in/out, change password)
│   ├── storage.py         File handling: CSV (users, catalog, activity), JSON (projects)
│   ├── planner.py         Estimate, ranking, add cheapest, Smart Buy, stock conflicts
│   ├── report.py          Bill text, TXT/CSV/PDF export, print, summaries, dashboard numbers
│   ├── context.py         AppContext - connects everything (used by GUI and CLI)
│   ├── cli.py             Terminal menu
│   └── test_app.py        Unit tests
├── splash/
│   ├── images/            logo.png, splash_background.png
│   └── data/              materials.csv, users.csv, projects/  (activity.csv is created on first use)
├── README.md
└── class_diagram.md
```

`backend/context.py` is the only file added to the planned structure; it keeps the GUI and CLI thin.

## Features

**Accounts** - sign up, log in/out, change password (salted PBKDF2 hash), separate projects per user.

**Materials** - 11 starter materials (8 standard + 3 bulk-discount), add/update/delete materials and
supplier offers, search by name or supplier, filter by category, sort by name/price/stock/category,
CSV import (merge or overwrite) and export, **low-stock alerts**.

**Supplier contact** - every offer stores the supplier's phone number. Phone numbers are shown in the
catalog, in the quote comparison, in the project lines, on the printed bill ("Supplier contacts"), and in a
supplier phone book tab. One click copies a number.

**Estimate & compare** - quantity from area and wastage %, suppliers ranked by total cost (bulk discounts
included), low-stock and not-enough-stock highlighting, add the cheapest available supplier, pick one
yourself, **Smart Buy** (split a big order across suppliers by stock), stock-conflict check.

**Project & bill** - budget, labour %, tax %, **bill discount %**, **client details** (name, phone, address, site),
grand total and budget status, remove line, **undo last line**, **clear all lines**, save/open/delete projects.

**Bill & reports** - preview, TXT / CSV / **PDF** export, **print**, category cost summary, dashboard, cost charts,
activity log.

Money order: materials -> + labour % -> subtotal -> - discount % -> + tax % on the discounted amount -> grand total.

## Printing

Windows uses the default printer through the system print command; macOS/Linux use `lp`. If no printer is
reachable the app tells you to save the bill as PDF instead.

## Data files

| File | Content |
|------|---------|
| `splash/data/materials.csv` | one row per material + supplier (name, category, unit, per_sqft, low_stock, tiers, supplier, phone, price, stock) |
| `splash/data/users.csv` | username, full name, salt, password hash |
| `splash/data/projects/*.json` | one file per project |
| `splash/data/activity.csv` | activity log |

Bulk tiers are written like `500:5;1000:10` = from 500 units 5% off, from 1000 units 10% off.
