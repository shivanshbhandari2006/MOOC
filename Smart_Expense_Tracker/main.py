import csv
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime
from pathlib import Path

DB_FILE = Path(__file__).with_name("expenses.db")
CATEGORIES = ["Food", "Travel", "Shopping", "Bills", "Education", "Health", "Salary", "Other"]


class ExpenseTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Expense Tracker")
        self.root.geometry("1100x720")
        self.root.minsize(900, 620)
        self.root.configure(bg="#f3f5f9")
        self.selected_id = None

        self.conn = sqlite3.connect(DB_FILE)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                kind TEXT NOT NULL,
                category TEXT NOT NULL,
                trans_date TEXT NOT NULL,
                note TEXT DEFAULT ''
            )
        """)
        self.conn.commit()

        self.setup_style()
        self.build_ui()
        self.refresh()

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10),
                        background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#e9edf5", foreground="#26334d")
        style.map("Treeview", background=[("selected", "#dbeafe")],
                  foreground=[("selected", "#172554")])
        style.configure("TCombobox", padding=6)
        style.configure("TEntry", padding=7)

    def build_ui(self):
        header = tk.Frame(self.root, bg="#172554", height=86)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="SMART EXPENSE TRACKER", bg="#172554", fg="white",
                 font=("Segoe UI", 20, "bold")).pack(anchor="w", padx=28, pady=(14, 0))
        tk.Label(header, text="Manage your money • Track income and spending",
                 bg="#172554", fg="#bfdbfe", font=("Segoe UI", 10)).pack(anchor="w", padx=30)

        self.cards = tk.Frame(self.root, bg="#f3f5f9")
        self.cards.pack(fill="x", padx=24, pady=18)
        self.balance_value = self.make_card(self.cards, "TOTAL BALANCE", "#1d4ed8")
        self.income_value = self.make_card(self.cards, "TOTAL INCOME", "#15803d")
        self.expense_value = self.make_card(self.cards, "TOTAL EXPENSE", "#b91c1c")

        content = tk.Frame(self.root, bg="#f3f5f9")
        content.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        left = tk.Frame(content, bg="white", padx=18, pady=16)
        left.pack(side="left", fill="y", padx=(0, 16))
        left.configure(width=300)
        left.pack_propagate(False)

        tk.Label(left, text="ADD TRANSACTION", bg="white", fg="#172554",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 14))
        self.title_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.kind_var = tk.StringVar(value="Expense")
        self.category_var = tk.StringVar(value="Food")
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.note_var = tk.StringVar()

        self.add_field(left, "Description", ttk.Entry(left, textvariable=self.title_var))
        self.add_field(left, "Amount (₹)", ttk.Entry(left, textvariable=self.amount_var))
        self.add_field(left, "Type", ttk.Combobox(left, textvariable=self.kind_var,
                       values=["Expense", "Income"], state="readonly"))
        self.add_field(left, "Category", ttk.Combobox(left, textvariable=self.category_var,
                       values=CATEGORIES, state="readonly"))
        self.add_field(left, "Date (YYYY-MM-DD)", ttk.Entry(left, textvariable=self.date_var))
        self.add_field(left, "Note (optional)", ttk.Entry(left, textvariable=self.note_var))

        self.save_btn = tk.Button(left, text="＋  Add Transaction", command=self.save_transaction,
                    bg="#2563eb", fg="white", activebackground="#1d4ed8",
                    activeforeground="white", relief="flat", font=("Segoe UI", 10, "bold"),
                    padx=10, pady=10, cursor="hand2")
        self.save_btn.pack(fill="x", pady=(12, 7))
        tk.Button(left, text="Clear Form", command=self.clear_form, bg="#e8edf5",
                  fg="#26334d", relief="flat", pady=8, cursor="hand2").pack(fill="x")

        right = tk.Frame(content, bg="#f3f5f9")
        right.pack(side="left", fill="both", expand=True)
        toolbar = tk.Frame(right, bg="#f3f5f9")
        toolbar.pack(fill="x", pady=(0, 10))
        tk.Label(toolbar, text="TRANSACTION HISTORY", bg="#f3f5f9",
                 fg="#172554", font=("Segoe UI", 13, "bold")).pack(side="left")
        tk.Button(toolbar, text="Export CSV", command=self.export_csv, bg="#0f766e",
                  fg="white", relief="flat", padx=12, pady=7, cursor="hand2").pack(side="right")

        filters = tk.Frame(right, bg="#f3f5f9")
        filters.pack(fill="x", pady=(0, 10))
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="All")
        search = ttk.Entry(filters, textvariable=self.search_var)
        search.pack(side="left", fill="x", expand=True, ipady=4)
        search.insert(0, "")
        search.bind("<KeyRelease>", lambda e: self.refresh_table())
        ttk.Combobox(filters, textvariable=self.filter_var,
                     values=["All", "Income", "Expense"], state="readonly",
                     width=12).pack(side="left", padx=8)
        self.filter_var.trace_add("write", lambda *_: self.refresh_table())

        table_frame = tk.Frame(right, bg="white")
        table_frame.pack(fill="both", expand=True)
        columns = ("date", "title", "category", "type", "amount")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headings = {"date": "DATE", "title": "DESCRIPTION", "category": "CATEGORY",
                    "type": "TYPE", "amount": "AMOUNT (₹)"}
        widths = {"date": 100, "title": 190, "category": 115, "type": 90, "amount": 110}
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], anchor="w" if col == "title" else "center")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.table.bind("<<TreeviewSelect>>", self.on_select)

        actions = tk.Frame(right, bg="#f3f5f9")
        actions.pack(fill="x", pady=10)
        tk.Button(actions, text="Edit Selected", command=self.load_selected,
                  bg="#dbeafe", fg="#1e40af", relief="flat", padx=14, pady=8).pack(side="left")
        tk.Button(actions, text="Delete Selected", command=self.delete_selected,
                  bg="#fee2e2", fg="#991b1b", relief="flat", padx=14, pady=8).pack(side="left", padx=8)
        self.status = tk.Label(actions, text="Select a transaction to edit or delete.",
                               bg="#f3f5f9", fg="#64748b", font=("Segoe UI", 9))
        self.status.pack(side="right")

    def make_card(self, parent, title, color):
        card = tk.Frame(parent, bg="white", padx=18, pady=13,
                        highlightbackground="#e3e8f0", highlightthickness=1)
        card.pack(side="left", fill="x", expand=True, padx=(0, 12))
        tk.Label(card, text=title, bg="white", fg="#64748b",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        value = tk.Label(card, text="₹0.00", bg="white", fg=color,
                         font=("Segoe UI", 19, "bold"))
        value.pack(anchor="w", pady=(5, 0))
        return value

    def add_field(self, parent, label, widget):
        tk.Label(parent, text=label, bg="white", fg="#475569",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(7, 4))
        widget.pack(fill="x", ipady=3)

    def save_transaction(self):
        title = self.title_var.get().strip()
        amount_text = self.amount_var.get().strip()
        trans_date = self.date_var.get().strip()
        if not title or not amount_text:
            messagebox.showwarning("Missing details", "Please enter a description and amount.")
            return
        try:
            amount = float(amount_text)
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid amount", "Enter an amount greater than zero.")
            return
        try:
            datetime.strptime(trans_date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Invalid date", "Use date format YYYY-MM-DD.")
            return

        values = (title, amount, self.kind_var.get(), self.category_var.get(),
                  trans_date, self.note_var.get().strip())
        if self.selected_id is None:
            self.conn.execute("""INSERT INTO transactions
                (title, amount, kind, category, trans_date, note)
                VALUES (?, ?, ?, ?, ?, ?)""", values)
            message = "Transaction added successfully."
        else:
            self.conn.execute("""UPDATE transactions SET title=?, amount=?, kind=?,
                category=?, trans_date=?, note=? WHERE id=?""", values + (self.selected_id,))
            message = "Transaction updated successfully."
        self.conn.commit()
        self.clear_form()
        self.refresh()
        self.status.config(text=message)

    def clear_form(self):
        self.selected_id = None
        self.title_var.set("")
        self.amount_var.set("")
        self.kind_var.set("Expense")
        self.category_var.set("Food")
        self.date_var.set(date.today().isoformat())
        self.note_var.set("")
        self.save_btn.config(text="＋  Add Transaction")

    def refresh(self):
        row = self.conn.execute("""SELECT
            COALESCE(SUM(CASE WHEN kind='Income' THEN amount ELSE 0 END),0),
            COALESCE(SUM(CASE WHEN kind='Expense' THEN amount ELSE 0 END),0)
            FROM transactions""").fetchone()
        income, expense = row
        self.income_value.config(text=f"₹{income:,.2f}")
        self.expense_value.config(text=f"₹{expense:,.2f}")
        self.balance_value.config(text=f"₹{income-expense:,.2f}")
        self.refresh_table()

    def refresh_table(self):
        for item in self.table.get_children():
            self.table.delete(item)
        query = """SELECT id, trans_date, title, category, kind, amount
                   FROM transactions WHERE title LIKE ?"""
        params = [f"%{self.search_var.get().strip()}%"]
        if self.filter_var.get() != "All":
            query += " AND kind=?"
            params.append(self.filter_var.get())
        query += " ORDER BY trans_date DESC, id DESC"
        for row in self.conn.execute(query, params):
            self.table.insert("", "end", iid=row[0],
                values=(row[1], row[2], row[3], row[4], f"{row[5]:,.2f}"))

    def on_select(self, _event):
        selected = self.table.selection()
        if selected:
            self.status.config(text=f"Selected transaction #{selected[0]}")

    def load_selected(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Select record", "Choose a transaction from the table first.")
            return
        self.selected_id = int(selected[0])
        row = self.conn.execute("""SELECT title, amount, kind, category, trans_date, note
                                   FROM transactions WHERE id=?""",
                                (self.selected_id,)).fetchone()
        if row:
            self.title_var.set(row[0])
            self.amount_var.set(str(row[1]))
            self.kind_var.set(row[2])
            self.category_var.set(row[3])
            self.date_var.set(row[4])
            self.note_var.set(row[5] or "")
            self.save_btn.config(text="Save Changes")
            self.status.config(text="Editing selected transaction.")

    def delete_selected(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Select record", "Choose a transaction from the table first.")
            return
        if messagebox.askyesno("Confirm delete", "Delete this transaction permanently?"):
            self.conn.execute("DELETE FROM transactions WHERE id=?", (int(selected[0]),))
            self.conn.commit()
            self.clear_form()
            self.refresh()
            self.status.config(text="Transaction deleted.")

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                    filetypes=[("CSV files", "*.csv")], initialfile="expense_report.csv")
        if not path:
            return
        rows = self.conn.execute("""SELECT trans_date, title, kind, category, amount, note
                                    FROM transactions ORDER BY trans_date DESC""").fetchall()
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["Date", "Description", "Type", "Category", "Amount", "Note"])
            writer.writerows(rows)
        messagebox.showinfo("Export complete", f"Report saved successfully:\n{path}")

    def close(self):
        self.conn.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = ExpenseTracker(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
