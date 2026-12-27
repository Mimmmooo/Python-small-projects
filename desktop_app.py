"""Modern, dependency-light desktop app for element lookup and shared expenses."""
from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal
from expense_history import load_history, save_history
from expense_reports import format_monthly_report
from expense_settlement import calculate_settlement
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from periodic_table import element_data, find_element, require_periodictable
from element_comparison import compare_elements
from periodic_layout import CATEGORY_COLORS, element_category, periodic_positions
from rent_calculator import expense_data, parse_amount

BG = "#0f172a"
PANEL = "#1e293b"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#38bdf8"


def _spreadsheet_safe(value) -> str:
    """Prevent user-controlled text from becoming a spreadsheet formula."""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


class ProjectApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Python Lab • Element Explorer & Expense Splitter")
        self.geometry("1000x700")
        self.minsize(760, 550)
        self.configure(bg=BG)
        self.last_expense = None
        self.history = load_history()
        self.setup_styles()
        self.build_header()
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=24, pady=(8, 24))
        self.element_tab = ttk.Frame(self.tabs, padding=18)
        self.expense_tab = ttk.Frame(self.tabs, padding=18)
        self.tabs.add(self.element_tab, text="  Element Explorer  ")
        self.tabs.add(self.expense_tab, text="  Expense Splitter  ")
        self.history_tab = ttk.Frame(self.tabs, padding=18)
        self.tabs.add(self.history_tab, text="  History  ")
        self.build_elements()
        self.build_expenses()
        self.build_history()

    def setup_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", font=("DejaVu Sans", 10))
        style.configure("TFrame", background=PANEL)
        style.configure("TLabel", background=PANEL, foreground=TEXT)
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        style.configure("Title.TLabel", background=PANEL, foreground=TEXT, font=("DejaVu Sans", 16, "bold"))
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=TEXT, padding=(18, 12))
        style.map("TNotebook.Tab", background=[("selected", "#0369a1")])
        style.configure("TEntry", padding=8, fieldbackground="#f8fafc", foreground="#0f172a")
        style.configure("TButton", padding=(14, 9), background="#0284c7", foreground="#ffffff")
        style.map("TButton", background=[("active", "#0369a1")])
        style.configure("Treeview", background="#0f172a", foreground=TEXT, fieldbackground="#0f172a", rowheight=30)
        style.configure("Treeview.Heading", background="#334155", foreground=TEXT)
        style.map("Treeview", background=[("selected", "#0369a1")])

    def build_header(self) -> None:
        frame = tk.Frame(self, bg=BG)
        frame.pack(fill="x", padx=26, pady=(22, 10))
        tk.Label(frame, text="PYTHON LAB", font=("DejaVu Sans", 22, "bold"), bg=BG, fg=TEXT).pack(anchor="w")
        tk.Label(frame, text="Explore chemistry. Split expenses accurately.", bg=BG, fg=MUTED).pack(anchor="w")

    def build_elements(self) -> None:
        tab = self.element_tab
        ttk.Label(tab, text="Element Explorer", style="Title.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Search by atomic number, name or symbol. Double-click a row to inspect.", style="Muted.TLabel").pack(anchor="w", pady=(3, 12))
        controls = ttk.Frame(tab)
        controls.pack(fill="x")
        self.element_query = tk.StringVar()
        entry = ttk.Entry(controls, textvariable=self.element_query)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Button(controls, text="Search", command=self.search_elements).pack(side="left")
        ttk.Button(controls, text="Show all", command=self.show_all_elements).pack(side="left", padx=(8, 0))
        ttk.Button(controls, text="2D Periodic Table", command=self.open_periodic_table).pack(side="left", padx=(8, 0))
        ttk.Button(controls, text="Compare 2", command=self.compare_selected_elements).pack(side="left", padx=(8, 0))
        entry.bind("<Return>", lambda _: self.search_elements())
        columns = ("number", "symbol", "name", "mass")
        wrapper = ttk.Frame(tab)
        wrapper.pack(fill="both", expand=True, pady=14)
        self.element_tree = ttk.Treeview(wrapper, columns=columns, show="headings", selectmode="extended")
        for key, label, width in (("number", "#", 70), ("symbol", "Symbol", 100), ("name", "Element", 220), ("mass", "Mass (u)", 130)):
            self.element_tree.heading(key, text=label)
            self.element_tree.column(key, width=width, anchor="center" if key != "name" else "w")
        scroll = ttk.Scrollbar(wrapper, orient="vertical", command=self.element_tree.yview)
        self.element_tree.configure(yscrollcommand=scroll.set)
        self.element_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.element_tree.bind("<<TreeviewSelect>>", self.select_element)
        self.element_query.trace_add("write", self.on_query_change)
        self.element_details = tk.StringVar(value="Select an element to view details.")
        ttk.Label(tab, textvariable=self.element_details, wraplength=800, justify="left").pack(anchor="w", pady=(2, 8))
        self.show_all_elements()

    def on_query_change(self, *_args) -> None:
        if hasattr(self, "_search_timer"):
            self.after_cancel(self._search_timer)
        self._search_timer = self.after(180, self.search_elements)

    def show_all_elements(self) -> None:
        self.element_query.set("")
        self.populate_elements("")

    def search_elements(self) -> None:
        self.populate_elements(self.element_query.get().strip())

    def populate_elements(self, query: str) -> None:
        self.element_tree.delete(*self.element_tree.get_children())
        try:
            table = require_periodictable()
            term = query.casefold()
            matches = [
                element for element in table.elements
                if 1 <= element.number <= 118 and (
                    not term or term in element.name.casefold()
                    or term in element.symbol.casefold()
                    or term == str(element.number)
                )
            ]
            for element in matches:
                self.element_tree.insert("", "end", iid=str(element.number), values=(
                    element.number, element.symbol, element.name.title(),
                    f"{element.mass:.4f}" if element.mass is not None else "N/A"
                ))
            self.element_details.set(f"{len(matches)} element(s) found. Select a row for details.")
        except (RuntimeError, ValueError) as exc:
            self.element_details.set(str(exc))
            messagebox.showerror("Element Explorer", str(exc), parent=self)

    def compare_selected_elements(self) -> None:
        selected = self.element_tree.selection()
        if len(selected) != 2:
            messagebox.showinfo(
                "Compare elements", "Select exactly two elements from the list first.", parent=self
            )
            return
        try:
            first = element_data(find_element(selected[0]))
            second = element_data(find_element(selected[1]))
            rows = compare_elements(first, second)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror("Compare elements", str(exc), parent=self)
            return
        window = tk.Toplevel(self)
        window.title(f'Compare {first["name"]} and {second["name"]}')
        window.configure(bg=BG)
        window.geometry("650x300")
        ttk.Label(window, text="Element comparison", style="Title.TLabel").pack(
            anchor="w", padx=16, pady=(14, 10)
        )
        columns = ("property", "first", "second")
        tree = ttk.Treeview(window, columns=columns, show="headings", height=6)
        for key, label, width in (
            ("property", "Property", 190), ("first", first["name"], 200),
            ("second", second["name"], 200),
        ):
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="center")
        for row in rows:
            tree.insert("", "end", values=(row["property"], row["first"], row["second"]))
        tree.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    def select_element(self, _event=None) -> None:
        selection = self.element_tree.selection()
        if not selection:
            return
        try:
            data = element_data(find_element(selection[0]))
            mass = data["atomic_mass_u"]
            density = data["density_g_cm3"]
            self.element_details.set(
                f'{data["name"]} ({data["symbol"]})  •  Atomic number: {data["atomic_number"]}\n'
                f'Mass: {mass if mass is not None else "N/A"} u  •  '
                f'Density: {density if density is not None else "N/A"} g/cm³'
            )
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror("Element Explorer", str(exc), parent=self)

    def open_periodic_table(self) -> None:
        try:
            table = require_periodictable()
        except RuntimeError as exc:
            messagebox.showerror("Periodic Table", str(exc), parent=self)
            return
        window = tk.Toplevel(self)
        window.title("Interactive Periodic Table")
        window.configure(bg=BG)
        window.geometry("1180x650")
        window.minsize(900, 520)
        tk.Label(window, text="PERIODIC TABLE", bg=BG, fg=TEXT,
                 font=("DejaVu Sans", 19, "bold")).pack(anchor="w", padx=18, pady=(14, 2))
        tk.Label(window, text="Select any element to inspect its properties.",
                 bg=BG, fg=MUTED).pack(anchor="w", padx=18, pady=(0, 10))
        filter_bar = tk.Frame(window, bg=BG)
        filter_bar.pack(fill="x", padx=16, pady=(0, 4))
        tk.Label(filter_bar, text="Filter by family:", bg=BG, fg=TEXT).pack(side="left")
        family_filter = tk.StringVar(value="All families")
        family_options = ["All families", *CATEGORY_COLORS.keys()]
        family_menu = ttk.Combobox(filter_bar, textvariable=family_filter,
                                   values=family_options, state="readonly", width=25)
        family_menu.pack(side="left", padx=8)
        family_count = tk.Label(filter_bar, text="118 elements", bg=BG, fg=MUTED)
        family_count.pack(side="left", padx=8)
        grid = tk.Frame(window, bg=BG)
        grid.pack(fill="both", expand=True, padx=14, pady=8)
        positions = periodic_positions()
        element_tiles = {}
        for column in range(18):
            grid.columnconfigure(column, weight=1, uniform="element")
        for row in range(9):
            grid.rowconfigure(row, weight=1, uniform="element")
        for number, (row, column) in positions.items():
            element = table.elements[number]
            category = element_category(number)
            tile = tk.Button(
                grid, text=f"{number}\n{element.symbol}", justify="center",
                bg=CATEGORY_COLORS[category], fg="#0f172a",
                activebackground="#f8fafc", activeforeground="#0f172a",
                relief="flat", bd=0, font=("DejaVu Sans", 9, "bold"),
                command=lambda n=number: self.show_table_element(n),
            )
            tile.grid(row=row, column=column, sticky="nsew", padx=2, pady=2)
            element_tiles[number] = (tile, category)
            tile.bind("<Enter>", lambda _event, w=tile, e=element, c=category:
                      w.configure(text=f"{e.name.title()}\n{e.symbol}\n{c}"))
            tile.bind("<Leave>", lambda _event, w=tile, e=element, n=number:
                      w.configure(text=f"{n}\n{e.symbol}"))
        def apply_family_filter(_event=None) -> None:
            selected = family_filter.get()
            visible = 0
            for tile, category in element_tiles.values():
                if selected == "All families" or category == selected:
                    tile.grid()
                    visible += 1
                else:
                    tile.grid_remove()
            family_count.configure(text=f"{visible} element(s)")

        family_menu.bind("<<ComboboxSelected>>", apply_family_filter)
        legend = tk.Frame(window, bg=BG)
        legend.pack(fill="x", padx=16, pady=(4, 14))
        for category, color in CATEGORY_COLORS.items():
            item = tk.Frame(legend, bg=BG)
            item.pack(side="left", padx=(0, 10))
            tk.Label(item, text="  ", bg=color).pack(side="left")
            tk.Label(item, text=category.title(), bg=BG, fg=TEXT,
                     font=("DejaVu Sans", 8)).pack(side="left", padx=3)

    def show_table_element(self, number: int) -> None:
        try:
            element = find_element(str(number))
            data = element_data(element)
            category = element_category(number)
            self.element_details.set(
                f'{data["name"]} ({data["symbol"]})  •  Atomic number: {number}  •  Family: {category.title()}\\n'
                f'Mass: {data["atomic_mass_u"] if data["atomic_mass_u"] is not None else "N/A"} u  •  '
                f'Density: {data["density_g_cm3"] if data["density_g_cm3"] is not None else "N/A"} g/cm³'
            )
            self.tabs.select(self.element_tab)
        except (RuntimeError, ValueError) as exc:
            messagebox.showerror("Element Explorer", str(exc), parent=self)

    def build_expenses(self) -> None:
        tab = self.expense_tab
        ttk.Label(tab, text="Expense Splitter", style="Title.TLabel").pack(anchor="w")
        ttk.Label(tab, text="Every cent is accounted for, even when the total does not divide evenly.", style="Muted.TLabel").pack(anchor="w", pady=(3, 14))
        form = ttk.Frame(tab)
        form.pack(fill="x")
        self.expense_fields = {}
        for row, (name, default) in enumerate((
            ("Rent", "6500"), ("Food", "2250.50"), ("Electricity", "499.50"), ("People", "3")
        )):
            ttk.Label(form, text=name).grid(row=row, column=0, sticky="w", pady=6, padx=(0, 16))
            variable = tk.StringVar(value=default)
            field = ttk.Entry(form, textvariable=variable, width=35)
            field.grid(row=row, column=1, sticky="ew", pady=6)
            field.bind("<Return>", lambda _: self.calculate())
            self.expense_fields[name] = variable
        form.columnconfigure(1, weight=1)
        buttons = ttk.Frame(tab)
        buttons.pack(fill="x", pady=(14, 10))
        ttk.Button(buttons, text="Calculate", command=self.calculate).pack(side="left")
        ttk.Button(buttons, text="Export CSV", command=self.export_csv).pack(side="left", padx=10)
        ttk.Button(buttons, text="Reset", command=self.reset_expenses).pack(side="left")
        ttk.Button(buttons, text="Copy summary", command=self.copy_summary).pack(side="left", padx=10)
        self.summary = tk.StringVar(value="Enter your expenses and press Calculate.")
        ttk.Label(tab, textvariable=self.summary, style="Title.TLabel", wraplength=800).pack(anchor="w", pady=(4, 8))
        self.chart = tk.Canvas(tab, height=90, bg=PANEL, highlightthickness=0)
        self.chart.pack(fill="x", pady=(0, 10))
        self.chart.bind("<Configure>", lambda _event: self.draw_chart())
        holder = ttk.Frame(tab)
        holder.pack(fill="both", expand=True)
        ttk.Label(tab, text="Optional payments: one participant per line, formatted as Name, amount. Leave blank for equal sharing.", style="Muted.TLabel").pack(anchor="w", pady=(8, 3))
        self.contribution_input = tk.Text(tab, height=3, bg="#0f172a", fg=TEXT, insertbackground=TEXT, relief="flat", wrap="none")
        self.contribution_input.pack(fill="x", pady=(0, 8))
        self.share_tree = ttk.Treeview(holder, columns=("person", "paid", "share", "net"), show="headings")
        for key, label in (("person", "Participant"), ("paid", "Paid"), ("share", "Fair share"), ("net", "Net balance")):
            self.share_tree.heading(key, text=label)
            self.share_tree.column(key, anchor="center", width=130)
        scrollbar = ttk.Scrollbar(holder, orient="vertical", command=self.share_tree.yview)
        self.share_tree.configure(yscrollcommand=scrollbar.set)
        self.share_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def calculate(self) -> None:
        try:
            amounts = [parse_amount(self.expense_fields[key].get()) for key in ("Rent", "Food", "Electricity")]
            people = int(self.expense_fields["People"].get().strip())
            result = expense_data(*amounts, people)
        except (ValueError, OverflowError) as exc:
            messagebox.showerror("Invalid expense", str(exc), parent=self)
            return
        total = sum(amounts)
        raw_contributions = self.contribution_input.get("1.0", "end").strip()
        try:
            if raw_contributions:
                contributions = []
                for line_number, line in enumerate(raw_contributions.splitlines(), 1):
                    if not line.strip():
                        continue
                    parts = line.rsplit(",", 1)
                    if len(parts) != 2:
                        raise ValueError(f"Line {line_number}: use Name, amount.")
                    contributions.append((parts[0].strip(), parse_amount(parts[1].strip())))
            else:
                contributions = [(f"Person {index}", Decimal(share))
                                 for index, share in enumerate(result["shares"], 1)]
            if len(contributions) != people:
                raise ValueError(
                    f"Enter exactly {people} participant payment line(s), one for each person."
                )
            settlement = calculate_settlement(total, contributions)
        except ValueError as exc:
            messagebox.showerror("Invalid contributions", str(exc), parent=self)
            return
        result["settlement"] = settlement
        self.last_expense = result
        self.history.append(dict(result, timestamp=datetime.now().isoformat(timespec="seconds")))
        self.history = self.history[-100:]
        try:
            save_history(self.history)
        except OSError as exc:
            messagebox.showwarning("History not saved", str(exc), parent=self)
        self.refresh_history()
        self.share_tree.delete(*self.share_tree.get_children())
        for participant in settlement["participants"]:
            self.share_tree.insert("", "end", values=(
                participant["name"], participant["paid"], participant["share"], participant["net"]
            ))
        transfers = "  •  ".join(
            f'{item["from"]} → {item["to"]}: {item["amount"]}'
            for item in settlement["transfers"]
        ) or "No repayments needed"
        self.summary.set(f'Total: {result["total"]}   •   {len(settlement["participants"])} people\n{transfers}')
        self.draw_chart()

    def draw_chart(self) -> None:
        self.chart.delete("all")
        if not self.last_expense:
            return
        from decimal import Decimal
        items = [(key, Decimal(self.last_expense[key])) for key in ("rent", "food", "electricity")]
        total = sum((amount for _, amount in items), Decimal(0))
        if not total:
            return
        colors = ("#38bdf8", "#a78bfa", "#34d399")
        x = 12.0
        width = max(self.chart.winfo_width() - 24, 1)
        for (key, amount), color in zip(items, colors):
            length = width * float(amount / total)
            if length > 0:
                self.chart.create_rectangle(x, 8, x + length, 38, fill=color, outline="")
            x += length
        for i, ((key, amount), color) in enumerate(zip(items, colors)):
            x = 12 + i * 170
            self.chart.create_rectangle(x, 57, x + 10, 69, fill=color, outline="")
            self.chart.create_text(x + 16, 63, text=key.title() + ": " + str(amount), anchor="w", fill=TEXT)

    def copy_summary(self) -> None:
        if self.last_expense is None:
            messagebox.showinfo("Copy summary", "Calculate expenses first.", parent=self)
            return
        lines = ["Total expenses: " + self.last_expense["total"]]
        settlement = self.last_expense.get("settlement", {})
        lines.append("")
        lines.append("Participants:")
        for person in settlement.get("participants", []):
            lines.append(
                f'{person["name"]}: paid {person["paid"]}, '
                f'share {person["share"]}, net {person["net"]}'
            )
        transfers = settlement.get("transfers", [])
        lines.append("")
        lines.append("Repayments:")
        if transfers:
            lines.extend(
                f'{item["from"]} pays {item["to"]}: {item["amount"]}'
                for item in transfers
            )
        else:
            lines.append("No repayments needed.")
        self.clipboard_clear()
        self.clipboard_append(chr(10).join(lines))
        self.update()

    def build_history(self) -> None:
        ttk.Label(self.history_tab, text="Recent calculations", style="Title.TLabel").pack(anchor="w")
        self.history_tree = ttk.Treeview(self.history_tab, columns=("date", "total", "people"), show="headings")
        for key, title in (("date", "Date"), ("total", "Total"), ("people", "People")):
            self.history_tree.heading(key, text=title)
        self.history_tree.pack(fill="both", expand=True, pady=12)
        actions = ttk.Frame(self.history_tab)
        actions.pack(fill="x")
        ttk.Button(actions, text="Restore selected", command=self.restore_history).pack(side="left")
        ttk.Button(actions, text="Export history", command=self.export_history).pack(side="left", padx=10)
        ttk.Button(actions, text="Clear history", command=self.clear_history).pack(side="left", padx=10)
        ttk.Button(actions, text="Monthly report", command=self.show_monthly_report).pack(side="left", padx=10)
        self.history_summary = tk.StringVar(value="")
        ttk.Label(self.history_tab, textvariable=self.history_summary, style="Muted.TLabel").pack(anchor="w", pady=(10, 0))
        self.refresh_history()

    def refresh_history(self) -> None:
        if not hasattr(self, "history_tree"):
            return
        self.history_tree.delete(*self.history_tree.get_children())
        for index in range(len(self.history) - 1, -1, -1):
            row = self.history[index]
            self.history_tree.insert("", "end", iid=str(index), values=(
                row.get("timestamp", ""), row.get("total", ""), row.get("people", "")
            ))
        from decimal import Decimal, InvalidOperation
        totals = []
        for row in self.history:
            try:
                totals.append(Decimal(str(row.get("total", "0"))))
            except InvalidOperation:
                continue
        combined = sum(totals, Decimal("0"))
        average = combined / len(totals) if totals else Decimal("0")
        self.history_summary.set(
            f"{len(totals)} saved calculations  •  Combined total: {combined:.2f}  •  Average: {average:.2f}"
        )

    def restore_history(self) -> None:
        selected = self.history_tree.selection()
        if not selected:
            return
        row = self.history[int(selected[0])]
        for label, key in (("Rent", "rent"), ("Food", "food"), ("Electricity", "electricity"), ("People", "people")):
            self.expense_fields[label].set(str(row.get(key, "")))
        self.contribution_input.delete("1.0", "end")
        participants = row.get("settlement", {}).get("participants", [])
        if participants:
            restored_lines = [
                f'{person.get("name", "")}, {person.get("paid", "")}'
                for person in participants
            ]
            self.contribution_input.insert("1.0", "\n".join(restored_lines))
        self.tabs.select(self.expense_tab)

    def show_monthly_report(self) -> None:
        if not self.history:
            messagebox.showinfo("Monthly report", "There is no saved expense history yet.", parent=self)
            return
        report = format_monthly_report(self.history)
        messagebox.showinfo("Monthly expense report", report, parent=self)

    def export_history(self) -> None:
        if not self.history:
            messagebox.showinfo("Export history", "There is no saved history to export.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialfile="expense_history.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow([
                    "Date", "Rent", "Food", "Electricity", "Total", "People",
                    "Shares", "Participant Payments", "Repayments",
                ])
                for row in self.history:
                    settlement = row.get("settlement", {})
                    participants = settlement.get("participants", [])
                    transfers = settlement.get("transfers", [])
                    payment_text = "; ".join(
                        f'{person.get("name", "")}: {person.get("paid", "")}'
                        for person in participants
                    )
                    repayment_text = "; ".join(
                        f'{item.get("from", "")} -> {item.get("to", "")}: {item.get("amount", "")}'
                        for item in transfers
                    )
                    writer.writerow([
                        _spreadsheet_safe(row.get("timestamp", "")),
                        _spreadsheet_safe(row.get("rent", "")),
                        _spreadsheet_safe(row.get("food", "")),
                        _spreadsheet_safe(row.get("electricity", "")),
                        _spreadsheet_safe(row.get("total", "")),
                        _spreadsheet_safe(row.get("people", "")),
                        _spreadsheet_safe("; ".join(row.get("shares", []))),
                        _spreadsheet_safe(payment_text),
                        _spreadsheet_safe(repayment_text),
                    ])
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc), parent=self)
        else:
            messagebox.showinfo("Export complete", f"Saved to:\n{path}", parent=self)

    def clear_history(self) -> None:
        if not messagebox.askyesno("Clear history", "Delete all saved calculations?", parent=self):
            return
        try:
            save_history([])
        except OSError as exc:
            messagebox.showerror("History error", str(exc), parent=self)
            return
        self.history.clear()
        self.refresh_history()

    def reset_expenses(self) -> None:
        for key in self.expense_fields:
            self.expense_fields[key].set("")
        self.last_expense = None
        self.contribution_input.delete("1.0", "end")
        self.draw_chart()
        self.share_tree.delete(*self.share_tree.get_children())
        self.summary.set("Enter your expenses and press Calculate.")

    def export_csv(self) -> None:
        if self.last_expense is None:
            messagebox.showinfo("Export CSV", "Calculate expenses first.", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialfile="expense_split.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(["Category", "Amount"])
                for key in ("rent", "food", "electricity", "total"):
                    writer.writerow([key.title(), self.last_expense[key]])
                writer.writerow([])
                writer.writerow(["Participant", "Paid", "Fair share", "Net balance"])
                settlement = self.last_expense.get("settlement", {})
                for participant in settlement.get("participants", []):
                    writer.writerow([
                        _spreadsheet_safe(participant["name"]),
                        participant["paid"], participant["share"], participant["net"],
                    ])
                writer.writerow([])
                writer.writerow(["From", "To", "Repayment"])
                for transfer in settlement.get("transfers", []):
                    writer.writerow([
                        _spreadsheet_safe(transfer["from"]),
                        _spreadsheet_safe(transfer["to"]),
                        transfer["amount"],
                    ])
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc), parent=self)
        else:
            messagebox.showinfo("Export complete", f"Saved to:\n{path}", parent=self)


if __name__ == "__main__":
    try:
        ProjectApp().mainloop()
    except tk.TclError as exc:
        raise SystemExit(f"GUI unavailable: {exc}. Start a graphical desktop session.") from exc
