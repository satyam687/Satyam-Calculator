import tkinter as tk
from tkinter import ttk, messagebox
import math
import datetime
import mysql.connector
import requests
import numpy as np

# Optional matplotlib import for graphing
try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("Matplotlib not installed. Graph mode disabled. Install with: pip install matplotlib")

# MySQL Connection
try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Satyam@123",
        database="Informationstor"
    )
    cursor = db.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            expression TEXT
        )
    """)
    db.commit()
except mysql.connector.Error as err:
    print(f"MySQL Error: {err}")
    db = None
    cursor = None


class RoundedButton(tk.Button):
    def __init__(self, master=None, **kw):
        tk.Button.__init__(self, master, **kw)
        self.default_bg = kw.get('bg', self['bg'])
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)

    def _on_enter(self, e):
        try:
            self['bg'] = self._hover_bg
        except Exception:
            self['bg'] = self.default_bg

    def _on_leave(self, e):
        self['bg'] = self.default_bg


class CalculatorApp:
    def __init__(self, root):
        self.root = root
        root.title('Satyam Calculator')
        root.geometry('560x800')
        root.minsize(560, 520)

        # DB
        self.use_db = db is not None
        self.db = db
        self.cursor = cursor

        # Theme vars
        self.theme = tk.StringVar(value='light')
        self.bg_light = '#F7F3E8'
        self.bg_dark = '#0F1720'
        self.card_light = '#FBF7EF'
        self.card_dark = '#15202B'
        self.text_light = '#000000'
        self.text_dark = '#FFFFFF'

        # Memory and history
        self.memory = 0.0
        self.memory_stored = False
        self.history = []

        # Modes
        self.mode = tk.StringVar(value='Standard')
        self.base_mode = 'dec'

        # Layout rows
        self.standard_rows = [
            ['%', 'CE', 'C', '⌫'],
            ['1/x', 'x²', '√x', '÷'],
            ['7', '8', '9', '×'],
            ['4', '5', '6', '-'],
            ['1', '2', '3', '+'],
            ['±', '0', '.', '=']
        ]
        self.scientific_rows = [
            ['sin', 'cos', 'tan', 'π'],
            ['ln', 'log10', 'e', 'exp'],
            ['(', ')', '√', '^'],
            ['7', '8', '9', '÷'],
            ['4', '5', '6', '×'],
            ['1', '2', '3', '-'],
            ['±', '0', '.', '=']
        ]
        self.prog_rows = [
            ['A', 'B', 'C', 'D'],
            ['E', 'F', '<<', '>>'],
            ['7', '8', '9', '÷'],
            ['4', '5', '6', '×'],
            ['1', '2', '3', '-'],
            ['±', '0', '.', '=']
        ]

        # Unit defs
        self.unit_defs = {
            'length': {
                'factors': {'m': 1.0, 'cm': 0.01, 'km': 1000.0, 'inch': 0.0254, 'ft': 0.3048, 'mile': 1609.34},
                'units': ['m', 'cm', 'km', 'inch', 'ft', 'mile']
            },
            'mass': {
                'factors': {'kg': 1.0, 'g': 0.001, 'lb': 0.453592, 'oz': 0.0283495},
                'units': ['kg', 'g', 'lb', 'oz']
            },
            'temperature': {
                'to_base': {'C': lambda v: v, 'F': lambda v: (v - 32) * 5 / 9, 'K': lambda v: v - 273.15},
                'from_base': {'C': lambda b: b, 'F': lambda b: b * 9 / 5 + 32, 'K': lambda b: b + 273.15},
                'units': ['C', 'F', 'K']
            },
            'volume': {
                'factors': {'L': 0.001, 'mL': 1e-6, 'gal': 0.00378541, 'qt': 0.000946353},
                'units': ['L', 'mL', 'gal', 'qt']
            }
        }

        self._build_ui()
        self.apply_theme()
        self._load_history()

    def _load_history(self):
        self.history = []
        if self.use_db and self.cursor:
            try:
                self.cursor.execute("SELECT timestamp, expression FROM history ORDER BY id DESC LIMIT 200")
                rows = self.cursor.fetchall()
                for row in rows:
                    ts_str = row[0].strftime('%Y-%m-%d %H:%M:%S')
                    self.history.append(f"[{ts_str}] {row[1]}")
                self._refresh_history_listbox()
            except Exception:
                pass

    def _build_ui(self):
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        self.main_frame = tk.Frame(self.root)
        self.main_frame.grid(row=0, column=0, sticky='nsew')

        self.history_panel = tk.Frame(self.root, width=280)
        self.history_panel.grid(row=0, column=1, sticky='ns')
        self.history_panel.grid_propagate(False)

        top_frame = tk.Frame(self.main_frame)
        top_frame.pack(fill='x', pady=6, padx=8)

        tk.Label(top_frame, text='Calculator', font=('Segoe UI', 16, 'bold')).pack(side='left')

        modes = ['Standard', 'Scientific', 'Programmer', 'BMI', 'Currency', 'Unit', 'Financial']
        if HAS_MATPLOTLIB:
            modes.append('Graph')
        self.mode_buttons = {}
        tab_frame = tk.Frame(top_frame)
        tab_frame.pack(side='left', padx=20)
        for m in modes:
            b = tk.Radiobutton(tab_frame, text=m, variable=self.mode, value=m,
                               indicatoron=0, command=self._on_mode_change,
                               font=('Segoe UI', 9), width=10)
            b.pack(side='left', padx=1)
            self.mode_buttons[m] = b

        RoundedButton(top_frame, text='Age', width=6, command=self._toggle_age_panel).pack(side='left', padx=8)

        tk.Button(top_frame, text='Toggle Theme', command=self._toggle_theme).pack(side='right')

        mem_frame = tk.Frame(self.main_frame)
        mem_frame.pack(fill='x', padx=8, pady=(4, 8))
        mem_buttons = [
            ('MC', self.mem_clear), ('MR', self.mem_recall), ('M+', self.mem_add),
            ('M-', self.mem_sub), ('MS', self.mem_store)
        ]
        for (t, cmd) in mem_buttons:
            RoundedButton(mem_frame, text=t, width=6, command=cmd).pack(side='left', padx=6)

        self.content_frame = tk.Frame(self.main_frame)
        self.content_frame.pack(fill='both', expand=True, padx=8, pady=8)

        disp_frame = tk.Frame(self.content_frame)
        disp_frame.pack(fill='x')
        self.display_var = tk.StringVar()
        self.display = tk.Entry(disp_frame, textvariable=self.display_var,
                                font=('Segoe UI', 28), justify='right', bd=0)
        self.display.pack(fill='x', padx=6, ipady=12)

        self.buttons_frame = tk.Frame(self.content_frame)
        self.buttons_frame.pack(fill='both', expand=True, pady=6)

        self._build_standard_layout()

        self._build_history_panel()

        self.age_panel = tk.Frame(self.root, width=300, bg=self.card_light)
        self.age_visible = False
        self.age_panel.place(x=self.root.winfo_width(), y=0, height=self.root.winfo_height())
        self._build_age_panel()

        self.root.bind('<Configure>', self._on_root_configure)

    def _build_history_panel(self):
        hp = self.history_panel
        tk.Label(hp, text='History', font=('Segoe UI', 14, 'bold')).pack(anchor='nw', padx=12, pady=(10, 6))
        self.history_listbox = tk.Listbox(hp)
        self.history_listbox.pack(fill='both', expand=True, padx=10, pady=6)
        tk.Button(hp, text='Clear History', command=self._clear_history).pack(pady=8)

    def _build_age_panel(self):
        p = self.age_panel
        p.grid_propagate(False)
        tk.Label(p, text='Age Calculator', font=('Segoe UI', 14, 'bold')).pack(pady=8)

        row = tk.Frame(p)
        row.pack(pady=4)
        tk.Label(row, text='DOB (DD/MM/YYYY):').pack(side='left')
        self.dob_var = tk.StringVar()
        tk.Entry(row, textvariable=self.dob_var).pack(side='left', padx=6)

        tk.Button(p, text='Calculate Age', command=self._calculate_age).pack(pady=8)

        self.age_result = tk.Label(p, text='', justify='left')
        self.age_result.pack(padx=8, pady=6)

        tk.Button(p, text='Close', command=self._toggle_age_panel).pack(side='bottom', pady=8)

    def _on_root_configure(self, event=None):
        if not self.age_visible:
            try:
                self.age_panel.place(x=self.root.winfo_width(), y=0, height=self.root.winfo_height())
            except Exception:
                pass
        else:
            try:
                self.age_panel.place(x=self.root.winfo_width()-300, y=0, height=self.root.winfo_height())
            except Exception:
                pass

    def _clear_buttons_frame(self):
        for w in self.buttons_frame.winfo_children():
            w.destroy()

    def _build_button_grid(self, rows):
        for row in rows:
            row_frame = tk.Frame(self.buttons_frame)
            row_frame.pack(fill='x', pady=2)
            for text in row:
                if text == '=':
                    b = RoundedButton(row_frame, text=text, width=6, height=2, command=self._calculate)
                else:
                    b = RoundedButton(row_frame, text=text, width=6, height=2, command=lambda v=text: self._button_press(v))
                b.pack(side='left', expand=True, fill='x', padx=4)

    def _build_standard_layout(self):
        self._clear_buttons_frame()
        self._build_button_grid(self.standard_rows)

    def _build_scientific_layout(self):
        self._clear_buttons_frame()
        self._build_button_grid(self.scientific_rows)

    def _build_programmer_layout(self):
        self._clear_buttons_frame()
        top = tk.Frame(self.buttons_frame)
        top.pack(fill='x', pady=2)
        for t in ['DEC', 'HEX', 'BIN', 'OCT']:
            RoundedButton(top, text=t, width=6, height=2, command=lambda v=t: self._prog_convert(v)).pack(side='left', expand=True, fill='x', padx=4)
        self._build_button_grid(self.prog_rows)

    def _build_bmi_layout(self):
        self._clear_buttons_frame()
        f = tk.Frame(self.buttons_frame)
        f.pack(fill='both', expand=True)

        tk.Label(f, text='Height (cm):').pack(pady=6)
        self.height_var = tk.StringVar()
        tk.Entry(f, textvariable=self.height_var).pack()

        tk.Label(f, text='Weight (kg):').pack(pady=6)
        self.weight_var = tk.StringVar()
        tk.Entry(f, textvariable=self.weight_var).pack()

        tk.Button(f, text='Calculate BMI', command=self._calculate_bmi).pack(pady=12)
        self.bmi_result = tk.Label(f, text='')
        self.bmi_result.pack()

    def _build_currency_layout(self):
        self._clear_buttons_frame()
        f = tk.Frame(self.buttons_frame)
        f.pack(fill='both', expand=True)

        currencies = ['USD', 'EUR', 'GBP', 'INR', 'JPY', 'CAD', 'AUD']

        row1 = tk.Frame(f)
        row1.pack(pady=6)
        tk.Label(row1, text='From:').pack(side='left')
        self.from_currency = tk.StringVar(value='USD')
        ttk.Combobox(row1, textvariable=self.from_currency, values=currencies, state='readonly', width=10).pack(side='left', padx=6)

        row2 = tk.Frame(f)
        row2.pack(pady=6)
        tk.Label(row2, text='To:').pack(side='left')
        self.to_currency = tk.StringVar(value='EUR')
        ttk.Combobox(row2, textvariable=self.to_currency, values=currencies, state='readonly', width=10).pack(side='left', padx=6)

        row3 = tk.Frame(f)
        row3.pack(pady=6)
        tk.Label(row3, text='Amount:').pack(side='left')
        self.amount_var = tk.StringVar()
        tk.Entry(row3, textvariable=self.amount_var, width=15).pack(side='left', padx=6)

        tk.Button(f, text='Convert', command=self._calculate_currency).pack(pady=12)
        self.currency_result = tk.Label(f, text='')
        self.currency_result.pack()

    def _build_unit_layout(self):
        self._clear_buttons_frame()
        f = tk.Frame(self.buttons_frame)
        f.pack(fill='both', expand=True)

        tk.Label(f, 'Category:').pack(pady=5)
        categories = list(self.unit_defs.keys())
        self.unit_category = tk.StringVar(value=categories[0])
        cat_combo = ttk.Combobox(f, textvariable=self.unit_category, values=categories, state='readonly')
        cat_combo.pack(pady=5)
        cat_combo.bind('<<ComboboxSelected>>', self._update_units)

        row_from = tk.Frame(f)
        row_from.pack(pady=5)
        tk.Label(row_from, 'From:').pack(side='left')
        self.from_unit_var = tk.StringVar()
        self.from_combo = ttk.Combobox(row_from, textvariable=self.from_unit_var, state='readonly', width=10)
        self.from_combo.pack(side='left', padx=5)

        row_to = tk.Frame(f)
        row_to.pack(pady=5)
        tk.Label(row_to, 'To:').pack(side='left')
        self.to_unit_var = tk.StringVar()
        self.to_combo = ttk.Combobox(row_to, textvariable=self.to_unit_var, state='readonly', width=10)
        self.to_combo.pack(side='left', padx=5)

        row_val = tk.Frame(f)
        row_val.pack(pady=5)
        tk.Label(row_val, 'Value:').pack(side='left')
        self.unit_value_var = tk.StringVar()
        tk.Entry(row_val, textvariable=self.unit_value_var, width=10).pack(side='left', padx=5)

        tk.Button(f, 'Convert', command=self._convert_unit).pack(pady=10)
        self.unit_result = tk.Label(f, text='', font=('Segoe UI', 12))
        self.unit_result.pack(pady=5)

        self._update_units()

    def _build_financial_layout(self):
        self._clear_buttons_frame()
        f = tk.Frame(self.buttons_frame)
        f.pack(fill='both', expand=True)

        tk.Label(f, text='Financial Calculator', font=('Segoe UI', 12, 'bold')).pack(pady=10)

        # Type selection
        type_frame = tk.Frame(f)
        type_frame.pack(pady=5)
        self.fin_type = tk.StringVar(value='Compound')
        self.fin_type.trace('w', self._on_fin_type_change)
        tk.Radiobutton(type_frame, text='Compound Interest', variable=self.fin_type, value='Compound').pack(side='left', padx=10)
        tk.Radiobutton(type_frame, text='Loan Amortization', variable=self.fin_type, value='Loan').pack(side='left', padx=10)

        # Common inputs
        tk.Label(f, text='Annual Rate (%):').pack(pady=5)
        self.rate_var = tk.StringVar()
        tk.Entry(f, textvariable=self.rate_var).pack()

        tk.Label(f, text='Time/Term (years):').pack(pady=5)
        self.time_var = tk.StringVar()
        tk.Entry(f, textvariable=self.time_var).pack()

        tk.Label(f, text='Per Year (n, e.g., 12 for monthly):').pack(pady=5)
        self.freq_var = tk.StringVar(value='12')
        tk.Entry(f, textvariable=self.freq_var).pack()

        # Compound/Loan specific
        self.compound_frame = tk.Frame(f)
        tk.Label(self.compound_frame, text='Principal/Amount (P):').pack(pady=5)
        self.principal_var = tk.StringVar()
        tk.Entry(self.compound_frame, textvariable=self.principal_var).pack()

        # Results
        tk.Button(f, text='Calculate', command=self._calculate_financial).pack(pady=12)
        self.fin_result = tk.Label(f, text='', justify='left', font=('Segoe UI', 12))
        self.fin_result.pack(pady=5)

        # Amortization table
        sched_label = tk.Label(f, text='Amortization Schedule', font=('Segoe UI', 10, 'bold'))
        sched_label.pack(pady=(10,0))

        self.amort_frame = tk.Frame(f)
        self.amort_frame.pack(fill='x', pady=5)

        self.amort_scroll = ttk.Scrollbar(self.amort_frame)
        self.amort_scroll.pack(side="right", fill="y")

        self.amort_tree = ttk.Treeview(self.amort_frame, yscrollcommand=self.amort_scroll.set, columns=('Period', 'Payment', 'Principal', 'Interest', 'Balance'), show='headings', height=8)
        self.amort_tree.heading('Period', text='Period')
        self.amort_tree.heading('Payment', text='Payment')
        self.amort_tree.heading('Principal', text='Principal')
        self.amort_tree.heading('Interest', text='Interest')
        self.amort_tree.heading('Balance', text='Balance')
        self.amort_tree.column('Period', width=50, anchor='center')
        self.amort_tree.column('Payment', width=80, anchor='e')
        self.amort_tree.column('Principal', width=80, anchor='e')
        self.amort_tree.column('Interest', width=80, anchor='e')
        self.amort_tree.column('Balance', width=80, anchor='e')
        self.amort_tree.pack(side="left", fill="both", expand=True)
        self.amort_scroll.config(command=self.amort_tree.yview)

        # Amortization graph frame
        graph_label = tk.Label(f, text='Amortization Visualization', font=('Segoe UI', 10, 'bold'))
        graph_label.pack(pady=(10,0))

        self.amort_graph_frame = tk.Frame(f)
        self.amort_graph_frame.pack(fill='both', expand=True, pady=5)

        self._on_fin_type_change()

    def _on_fin_type_change(self, *args):
        fin_type = self.fin_type.get()
        if fin_type in ['Compound', 'Loan']:
            self.compound_frame.pack(pady=5)
        else:
            self.compound_frame.pack_forget()

    def _build_graph_layout(self):
        if not HAS_MATPLOTLIB:
            messagebox.showerror('Graph', 'Matplotlib not installed. Install with: pip install matplotlib')
            self.mode.set('Standard')
            self._on_mode_change()
            return
        self._clear_buttons_frame()
        controls_frame = tk.Frame(self.buttons_frame)
        controls_frame.pack(fill='x', pady=10)

        tk.Label(controls_frame, 'Function (e.g., sin(x)):').pack()
        self.func_var = tk.StringVar(value='sin(x)')
        tk.Entry(controls_frame, textvariable=self.func_var, width=20).pack(pady=5)

        xframe = tk.Frame(controls_frame)
        xframe.pack(pady=5)
        tk.Label(xframe, 'x from').pack(side='left')
        self.xmin_var = tk.StringVar(value='-10')
        tk.Entry(xframe, textvariable=self.xmin_var, width=8).pack(side='left', padx=2)
        tk.Label(xframe, 'to').pack(side='left', padx=5)
        self.xmax_var = tk.StringVar(value='10')
        tk.Entry(xframe, textvariable=self.xmax_var, width=8).pack(side='left', padx=2)

        tk.Button(controls_frame, text='Plot', command=self._plot_graph).pack(pady=10)

        self.graph_canvas_frame = tk.Frame(self.buttons_frame)
        self.graph_canvas_frame.pack(fill='both', expand=True)

    def _update_units(self, event=None):
        cat = self.unit_category.get()
        if cat in self.unit_defs:
            units = self.unit_defs[cat]['units']
            self.from_combo['values'] = units
            self.to_combo['values'] = units
            if units:
                self.from_unit_var.set(units[0])
                self.to_unit_var.set(units[0] if len(units) == 1 else units[1])

    def _on_mode_change(self):
        m = self.mode.get()
        if m == 'Standard':
            self._build_standard_layout()
        elif m == 'Scientific':
            self._build_scientific_layout()
        elif m == 'Programmer':
            self._build_programmer_layout()
        elif m == 'BMI':
            self._build_bmi_layout()
        elif m == 'Currency':
            self._build_currency_layout()
        elif m == 'Unit':
            self._build_unit_layout()
        elif m == 'Financial':
            self._build_financial_layout()
        elif m == 'Graph':
            self._build_graph_layout()
        self.apply_theme()

    def _button_press(self, val):
        m = self.mode.get()
        if val in ['sin', 'cos', 'tan', 'ln', 'log10', 'pi', 'π', 'e', 'exp']:
            if val == 'π' or val == 'pi':
                to_insert = str(np.pi)
            elif val == 'e':
                to_insert = str(np.e)
            elif val == 'sin':
                to_insert = 'np.sin('
            elif val == 'cos':
                to_insert = 'np.cos('
            elif val == 'tan':
                to_insert = 'np.tan('
            elif val == 'ln':
                to_insert = 'np.log('
            elif val == 'log10':
                to_insert = 'np.log10('
            elif val == 'exp':
                to_insert = 'np.exp('
            else:
                to_insert = val
            self.display_var.set(self.display_var.get() + to_insert)
            return

        if m == 'Programmer' and val in ['A', 'B', 'C', 'D', 'E', 'F', '<<', '>>']:
            self.display_var.set(self.display_var.get() + val)
            return

        if val in ['1/x', 'x²', '√x', '√', '%']:
            try:
                cur = self.display_var.get().strip()
                if not cur:
                    return
                e = cur.replace('×', '*').replace('÷', '/')
                v = eval(e, {'math': math, 'np': np, '__builtins__': {}})
                if val == '%':
                    res = v / 100
                    op_str = '%'
                elif val == '1/x':
                    res = 1 / v if v != 0 else float('inf')
                    op_str = '1/x'
                elif val == 'x²':
                    res = v ** 2
                    op_str = '²'
                elif val in ['√x', '√']:
                    res = np.sqrt(abs(v))
                    op_str = '√'
                self.display_var.set(str(res))
                self._add_history(f"{cur} {op_str} = {res}")
            except Exception:
                self.display_var.set('Error')
            return

        if val in ['±', '+/-']:
            cur = self.display_var.get()
            if cur.startswith('-'):
                self.display_var.set(cur[1:])
            else:
                self.display_var.set('-' + cur)
            return

        map_ops = {'×': '*', '÷': '/', '^': '**'}
        to_insert = map_ops.get(val, val)
        self.display_var.set(self.display_var.get() + to_insert)

    def _clear_all(self):
        self.display_var.set('')

    def _clear_entry(self):
        cur = self.display_var.get()
        if not cur:
            return
        ops = '+-*/÷×'
        last_op = -1
        for i in range(len(cur) - 1, -1, -1):
            if cur[i] in ops:
                last_op = i + 1
                break
        if last_op != -1:
            self.display_var.set(cur[:last_op])
        else:
            self.display_var.set('')

    def _backspace(self):
        cur = self.display_var.get()
        self.display_var.set(cur[:-1])

    def _calculate(self):
        expr = self.display_var.get()
        if not expr:
            return
        m = self.mode.get()
        try:
            expr = expr.replace('×', '*').replace('÷', '/')
            if m == 'Programmer':
                base_dict = {'dec': 10, 'hex': 16, 'bin': 2, 'oct': 8}
                base = base_dict[self.base_mode]
                out_dict = {10: str, 16: lambda x: hex(x), 2: lambda x: bin(x)[2:], 8: lambda x: oct(x)[2:]}
                out_func = out_dict[base]
                if any(c.isalpha() for c in expr if c.isalnum()):
                    v = int(expr, base)
                    result = out_func(v)
                else:
                    v = eval(expr, {'__builtins__': {}})
                    result = out_func(int(v))
                self.display_var.set(str(result))
                self._add_history(f"prog {expr} ({self.base_mode}) = {result}")
            else:
                result = eval(expr, {'math': math, 'np': np, '__builtins__': {}}, {})
                self.display_var.set(str(result))
                self._add_history(f"{expr} = {result}")
        except Exception:
            self.display_var.set('Error')
            self._add_history(f"{expr} -> Error")

    def _add_history(self, text):
        ts = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        item = f"[{ts}] {text}"
        self.history.insert(0, item)
        if len(self.history) > 200:
            self.history.pop()
        self._refresh_history_listbox()
        if self.use_db and self.cursor:
            try:
                self.cursor.execute("INSERT INTO history (expression) VALUES (%s)", (text,))
                self.db.commit()
            except Exception:
                pass

    def _refresh_history_listbox(self):
        self.history_listbox.delete(0, tk.END)
        for it in self.history:
            self.history_listbox.insert(tk.END, it)

    def _clear_history(self):
        self.history = []
        self._refresh_history_listbox()
        if self.use_db and self.cursor:
            try:
                self.cursor.execute("DELETE FROM history")
                self.db.commit()
            except Exception:
                pass

    # Memory ops
    def mem_clear(self):
        self.memory = 0.0
        self.memory_stored = False
        messagebox.showinfo('Memory', 'Memory cleared')

    def mem_recall(self):
        if self.memory_stored:
            self.display_var.set(str(self.memory))
        else:
            messagebox.showinfo('Memory', 'No value stored')

    def mem_add(self):
        try:
            val = float(self.display_var.get())
            self.memory += val
            self.memory_stored = True
            messagebox.showinfo('Memory', f'Added {val} to memory')
        except Exception:
            messagebox.showerror('Memory', 'Invalid number')

    def mem_sub(self):
        try:
            val = float(self.display_var.get())
            self.memory -= val
            self.memory_stored = True
            messagebox.showinfo('Memory', f'Subtracted {val} from memory')
        except Exception:
            messagebox.showerror('Memory', 'Invalid number')

    def mem_store(self):
        try:
            val = float(self.display_var.get())
            self.memory = val
            self.memory_stored = True
            messagebox.showinfo('Memory', f'Stored {val} in memory')
        except Exception:
            messagebox.showerror('Memory', 'Invalid number')

    def _prog_convert(self, mode):
        cur = self.display_var.get()
        try:
            if not cur:
                return
            base_dict = {'dec': 10, 'hex': 16, 'bin': 2, 'oct': 8}
            base = base_dict[mode.lower()]
            val = int(cur, base)
            self.base_mode = mode.lower()
            if mode.upper() == 'DEC':
                out = str(val)
            elif mode.upper() == 'HEX':
                out = hex(val)
            elif mode.upper() == 'BIN':
                out = bin(val)[2:]
            elif mode.upper() == 'OCT':
                out = oct(val)[2:]
            else:
                out = str(val)
            self.display_var.set(out)
            self._add_history(f"prog convert {cur} -> {out}")
        except Exception:
            self.display_var.set('Error')

    def _calculate_bmi(self):
        try:
            h_cm = float(self.height_var.get())
            w = float(self.weight_var.get())
            h_m = h_cm / 100.0
            bmi = w / (h_m * h_m)
            desc = ''
            if bmi < 18.5:
                desc = 'Underweight'
            elif bmi < 25:
                desc = 'Normal'
            elif bmi < 30:
                desc = 'Overweight'
            else:
                desc = 'Obese'
            self.bmi_result.config(text=f'BMI: {bmi:.2f} ({desc})')
            self._add_history(f'BMI calc: {w}kg, {h_cm}cm -> {bmi:.2f}')
        except Exception:
            messagebox.showerror('BMI', 'Invalid input')

    def _calculate_currency(self):
        try:
            amount = float(self.amount_var.get())
            from_ = self.from_currency.get()
            to_ = self.to_currency.get()
            if from_ == to_:
                rate = 1.0
                res = amount
            else:
                url = f"https://api.exchangerate-api.com/v4/latest/{from_}"
                r = requests.get(url).json()
                rate = r['rates'][to_]
                res = amount * rate
            self.currency_result.config(text=f"{amount} {from_} = {res:.2f} {to_} (rate: 1 {from_} = {rate:.4f} {to_})")
            self._add_history(f"Currency: {amount} {from_} to {to_} = {res:.2f}")
        except Exception:
            messagebox.showerror('Currency', 'Error fetching rates or invalid input')

    def _convert_unit(self):
        try:
            cat = self.unit_category.get()
            from_u = self.from_unit_var.get()
            to_u = self.to_unit_var.get()
            val = float(self.unit_value_var.get())
            if cat == 'temperature':
                to_base = self.unit_defs[cat]['to_base'][from_u]
                base = to_base(val)
                from_base = self.unit_defs[cat]['from_base'][to_u]
                res = from_base(base)
            else:
                factor_from = self.unit_defs[cat]['factors'][from_u]
                base = val * factor_from
                factor_to = self.unit_defs[cat]['factors'][to_u]
                res = base / factor_to
            self.unit_result.config(text=f"{val} {from_u} = {res:.6g} {to_u}")
            self._add_history(f"Unit: {val} {from_u} to {to_u} ({cat}) = {res:.6g}")
        except Exception as e:
            messagebox.showerror('Unit', str(e))

    def _calculate_financial(self):
        try:
            P = float(self.principal_var.get())
            r_annual = float(self.rate_var.get()) / 100
            t = float(self.time_var.get())
            n = float(self.freq_var.get())
            fin_type = self.fin_type.get()
            r = r_annual / n
            nt = n * t
            if fin_type == 'Compound':
                A = P * (1 + r) ** nt
                res_text = f'Future Value: {A:.2f}'
                hist_text = f'Compound: P={P}, r={r_annual*100}%, t={t}, n={n} -> A={A:.2f}'
                self.amort_tree.delete(*self.amort_tree.get_children())
                self.amort_tree.insert('', 'end', values=('', 'No amortization schedule for compound interest', '', '', ''))
                for child in self.amort_graph_frame.winfo_children():
                    child.destroy()
            else:  # Loan
                if r == 0:
                    M = P / nt
                else:
                    M = P * (r * (1 + r) ** nt) / ((1 + r) ** nt - 1)
                total_paid = M * nt
                interest = total_paid - P
                res_text = f'Monthly Payment: {M:.2f}\nTotal Paid: {total_paid:.2f}\nTotal Interest: {interest:.2f}'
                hist_text = f'Loan Amort: P={P}, r={r_annual*100}%, t={t}, n={n} -> M={M:.2f}, Total={total_paid:.2f}'
                self.amort_tree.delete(*self.amort_tree.get_children())
                balance = P
                cum_principal = 0
                cum_interest = 0
                periods = []
                cum_princ = []
                cum_int = []
                for period in range(1, int(nt)+1):
                    interest_period = balance * r
                    principal_period = M - interest_period
                    cum_principal += principal_period
                    cum_interest += interest_period
                    periods.append(period)
                    cum_princ.append(cum_principal)
                    cum_int.append(cum_interest)
                    balance -= principal_period
                    if balance < 0:
                        balance = 0
                    self.amort_tree.insert('', 'end', values=(period, f'{M:.2f}', f'{principal_period:.2f}', f'{interest_period:.2f}', f'{balance:.2f}'))
                # Plot cumulative principal and interest
                for child in self.amort_graph_frame.winfo_children():
                    child.destroy()
                if HAS_MATPLOTLIB:
                    fig = Figure(figsize=(6, 4), dpi=100)
                    ax = fig.add_subplot(111)
                    ax.plot(periods, cum_princ, label='Cumulative Principal', color='blue', linewidth=2)
                    ax.plot(periods, cum_int, label='Cumulative Interest', color='red', linewidth=2)
                    ax.set_xlabel('Period')
                    ax.set_ylabel('Amount')
                    ax.set_title('Cumulative Principal vs Interest Over Time')
                    ax.legend()
                    ax.grid(True, alpha=0.3)
                    canvas = FigureCanvasTkAgg(fig, self.amort_graph_frame)
                    canvas.draw()
                    canvas.get_tk_widget().pack(fill='both', expand=True)
            self.fin_result.config(text=res_text)
            self._add_history(hist_text)
        except Exception as e:
            messagebox.showerror('Financial', f'Invalid input: {str(e)}')

    def _plot_graph(self):
        if not HAS_MATPLOTLIB:
            messagebox.showerror('Graph', 'Matplotlib not installed.')
            return
        try:
            expr = self.func_var.get()
            xmin = float(self.xmin_var.get())
            xmax = float(self.xmax_var.get())
            x = np.linspace(xmin, xmax, 1000)
            safe_dict = {
                'x': x, 'sin': np.sin, 'cos': np.cos, 'tan': np.tan,
                'log': np.log, 'log10': np.log10, 'exp': np.exp,
                'sqrt': np.sqrt, 'pi': np.pi, 'e': np.e
            }
            y = eval(expr, {"__builtins__": {}}, safe_dict)
            for child in self.graph_canvas_frame.winfo_children():
                child.destroy()
            fig = Figure(figsize=(5, 4), dpi=100)
            ax = fig.add_subplot(111)
            ax.plot(x, y)
            ax.grid(True)
            canvas = FigureCanvasTkAgg(fig, self.graph_canvas_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(fill='both', expand=True)
            self._add_history(f"Graph: {expr} from {xmin} to {xmax}")
        except Exception as e:
            messagebox.showerror('Graph', str(e))

    def _toggle_age_panel(self):
        if self.age_visible:
            self._slide_age_out()
        else:
            self._slide_age_in()

    def _slide_age_in(self):
        self.age_visible = True
        width = 300
        start = self.root.winfo_width()
        target = start - width
        self.age_panel.place(x=start, y=0, height=self.root.winfo_height())

        def anim(x):
            if x <= target:
                self.age_panel.place(x=target, y=0, height=self.root.winfo_height())
                return
            x -= 20
            self.age_panel.place(x=x, y=0, height=self.root.winfo_height())
            self.root.after(8, lambda: anim(x))
        anim(start)

    def _slide_age_out(self):
        self.age_visible = False
        width = 300
        start = self.root.winfo_width() - width
        end = self.root.winfo_width()

        def anim(x):
            if x >= end:
                self.age_panel.place(x=end, y=0, height=self.root.winfo_height())
                return
            x += 20
            self.age_panel.place(x=x, y=0, height=self.root.winfo_height())
            self.root.after(8, lambda: anim(x))
        anim(start)

    def _calculate_age(self):
        s = self.dob_var.get().strip()
        try:
            d = datetime.datetime.strptime(s, '%d/%m/%Y').date()
        except Exception:
            messagebox.showerror('Age', 'Enter DOB as DD/MM/YYYY')
            return
        today = datetime.date.today()
        if d > today:
            messagebox.showerror('Age', 'DOB cannot be in the future')
            return
        years = today.year - d.year
        months = today.month - d.month
        days = today.day - d.day
        if days < 0:
            months -= 1
            prev_month = (today.replace(day=1) - datetime.timedelta(days=1)).day
            days += prev_month
        if months < 0:
            years -= 1
            months += 12
        total_days = (today - d).days
        total_hours = total_days * 24
        total_minutes = total_hours * 60
        next_bday_year = today.year if (today.month, today.day) < (d.month, d.day) else today.year + 1
        next_bday = datetime.date(next_bday_year, d.month, d.day)
        days_to_next = (next_bday - today).days
        res = (
            f'Age: {years} years, {months} months, {days} days\n'
            f'Total days: {total_days}\n'
            f'Total hours: {total_hours}\n'
            f'Total minutes: {total_minutes}\n'
            f'Next birthday in: {days_to_next} days ({next_bday})'
        )
        self.age_result.config(text=res)
        self._add_history(f"Age calc: {s} -> {years}y {months}m {days}d")

    def _toggle_theme(self):
        self.theme.set('dark' if self.theme.get() == 'light' else 'light')
        self.apply_theme()

    def apply_theme(self):
        if self.theme.get() == 'light':
            bg = self.bg_light
            card = self.card_light
            fg = self.text_light
        else:
            bg = self.bg_dark
            card = self.card_dark
            fg = self.text_dark

        self.root.configure(bg=bg)
        self.main_frame.configure(bg=bg)
        self.content_frame.configure(bg=bg)
        self.buttons_frame.configure(bg=bg)
        self.history_panel.configure(bg=card)
        self.age_panel.configure(bg=card)
        self.display.configure(bg=card, fg=fg)

        for widget in self.main_frame.winfo_children():
            try:
                widget.configure(bg=bg)
            except Exception:
                pass
        for b in self.buttons_frame.winfo_children():
            for w in b.winfo_children():
                if isinstance(w, (tk.Button, ttk.Combobox)):
                    try:
                        text = w.cget('text') if hasattr(w, 'cget') else w['text']
                        if text == '=':
                            w.configure(bg='#0059FF', fg='white')
                        else:
                            w.configure(bg=card, fg=fg)
                    except Exception:
                        pass


if __name__ == '__main__':
    root = tk.Tk()
    app = CalculatorApp(root)
    root.mainloop()