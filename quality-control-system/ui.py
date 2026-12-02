from __future__ import annotations

from datetime import date, datetime
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from models import МетодикаКонтроля, Несоответствие, ПартияПродукции, Проверка, РезультатСравнения
from services import РеестрПартий, СервисОтчётности, СервисПроверок, СервисУведомлений


PRIMARY_BLUE = "#2b528c"
DANGER_RED = "#b91c1c"
ERR_BG = "#fde8e0"


def _clear_root(root: tk.Tk) -> None:
    for widget in root.winfo_children():
        widget.destroy()


def _build_header(parent: tk.Widget, title_text: str) -> None:
    bar = tk.Frame(parent, bg=PRIMARY_BLUE, height=44)
    bar.pack(fill="x")
    bar.pack_propagate(False)
    tk.Label(
        bar,
        text=title_text,
        bg=PRIMARY_BLUE,
        fg="white",
        font=("Segoe UI", 12, "bold"),
        padx=16,
    ).pack(side="left", pady=8)


class ОкноВхода:
    """Экран авторизации."""

    USERS = {
        "melnichek.ia": ("1234", "контролёр ОТК"),
        "petrov.sv": ("1234", "мастер линии"),
    }

    def __init__(
        self,
        root: tk.Tk,
        on_success: Callable[[str], None],
    ) -> None:
        self._root = root
        self._on_success = on_success

    def показать(self) -> None:
        _clear_root(self._root)
        self._root.title("Система контроля качества продукции — вход")
        self._root.geometry("620x380")
        self._root.configure(bg="white")

        _build_header(self._root, "Система контроля качества продукции — вход")

        body = tk.Frame(self._root, bg="white", padx=30, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Вход в систему", bg="white", font=("Segoe UI", 15, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        tk.Label(
            body,
            text="Демо-учётки (пароль 1234): melnichek.ia (контролёр ОТК) | petrov.sv (мастер линии)",
            bg="white",
            fg="#64748b",
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 18))

        tk.Label(body, text="Логин:", bg="white", font=("Segoe UI", 11)).grid(
            row=2, column=0, sticky="w", pady=6, padx=(0, 16)
        )
        self._login_var = tk.StringVar(value="melnichek.ia")
        ttk.Entry(body, textvariable=self._login_var, width=42).grid(row=2, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Пароль:", bg="white", font=("Segoe UI", 11)).grid(
            row=3, column=0, sticky="w", pady=6, padx=(0, 16)
        )
        self._pass_var = tk.StringVar(value="1234")
        ttk.Entry(body, textvariable=self._pass_var, show="•", width=42).grid(
            row=3, column=1, sticky="ew", pady=6
        )

        self._err_label = tk.Label(
            body,
            text="",
            bg=ERR_BG,
            fg="#7f1d1d",
            font=("Segoe UI", 10),
            anchor="w",
            padx=10,
            pady=8,
            relief="solid",
            bd=1,
        )
        self._err_label.grid(row=4, column=1, sticky="ew", pady=(10, 14))
        self._err_label.grid_remove()

        btn_row = tk.Frame(body, bg="white")
        btn_row.grid(row=5, column=1, sticky="e", pady=(10, 0))

        tk.Button(
            btn_row,
            text="Войти",
            bg=PRIMARY_BLUE,
            fg="white",
            font=("Segoe UI", 10, "bold"),
            width=16,
            pady=6,
            relief="flat",
            command=self.войти,
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            btn_row,
            text="Выход",
            bg="#e2e8f0",
            fg="#1e293b",
            font=("Segoe UI", 10),
            width=14,
            pady=6,
            relief="flat",
            command=self._root.destroy,
        ).pack(side="left")

        body.columnconfigure(1, weight=1)

    def войти(self) -> None:
        логин = self._login_var.get().strip()
        пароль = self._pass_var.get().strip()
        record = self.USERS.get(логин)
        if record and record[0] == пароль:
            self._err_label.grid_remove()
            self._on_success(record[1])
        else:
            self._err_label.config(text="Неверный логин или пароль")
            self._err_label.grid()


class ОкноПроверки:
    """<<UI>> Рабочее окно контролёра ОТК."""

    def __init__(
        self,
        root: tk.Tk,
        реестр: РеестрПартий,
        сервисПроверок: СервисПроверок,
        on_logout: Callable[[], None],
    ) -> None:
        self._root = root
        self._реестр: РеестрПартий = реестр
        self._сервисПроверок: СервисПроверок = сервисПроверок
        self._текущаяПроверка: Проверка | None = None
        self._on_logout = on_logout

        self._текущаяПартия: ПартияПродукции | None = None
        self._доступныеМетодики: list[МетодикаКонтроля] = []
        self._последнийРезультат: РезультатСравнения | None = None
        self._измеренныеСтроки: list[str] = ["20.034", "180.2", "1.2"]

    def зарегистрироватьПартию(self, вид: str, количество: int, дата: date, заказ: str) -> None:
        участок = getattr(self, "_reg_area_var", None)
        участок_знач = участок.get() if участок else "Механический участок № 2"
        self._реестр.зарегистрироватьПартию(вид, количество, дата, заказ, участок_знач)
        self.показатьСписокПартий()

    def открытьКарточкуПроверки(self, номерПартии: str) -> None:
        партия = self._реестр.найтиПартию(номерПартии)
        if партия is None:
            messagebox.showwarning("Внимание", f"Партия {номерПартии} не найдена.")
            return
        self._текущаяПартия = партия
        self._доступныеМетодики = self._сервисПроверок.начатьПроверку(номерПартии)
        self._текущаяПроверка = None
        self._последнийРезультат = None
        self._измеренныеСтроки = ["20.034", "180.2", "1.2"]
        self._показатьКарточкуПроверки()

    def выбратьМетодику(self, методика: МетодикаКонтроля) -> None:
        if self._текущаяПартия is None:
            return
        self._текущаяПроверка = self._сервисПроверок.создатьПроверку(self._текущаяПартия, методика)
        self._последнийРезультат = None
        self._показатьКарточкуПроверки()

    def ввестиРезультатыИзмерений(self, значения: list[float]) -> None:
        if self._текущаяПроверка is None:
            messagebox.showwarning("Внимание", "Сначала выберите методику контроля.")
            return
        self._последнийРезультат = self._сервисПроверок.сформироватьЗаключение(
            self._текущаяПроверка, значения
        )
        self._показатьКарточкуПроверки(показать_заключение=True)

    def заполнитьАкт(self, видДефекта: str, критичность: str, описание: str = "") -> None:
        if self._текущаяПроверка is None:
            return
        акт = self._сервисПроверок.оформитьНесоответствие(
            self._текущаяПроверка, видДефекта, критичность, описание
        )
        messagebox.showinfo(
            "Акт зарегистрирован",
            f"Акт {акт.номерАкта} оформлен.\nОтветственный: {акт.ответственный}\n"
            f"Уведомление направлено мастеру производственной линии.",
        )
        self.показатьСписокПартий()

    def показатьСписокПартий(self) -> None:
        _clear_root(self._root)
        self._root.title("Система контроля качества продукции — Окно проверки")
        self._root.geometry("920x500")
        self._root.configure(bg="white")

        _build_header(self._root, "Система контроля качества продукции — Окно проверки")

        body = tk.Frame(self._root, bg="white", padx=20, pady=16)
        body.pack(fill="both", expand=True)

        top_row = tk.Frame(body, bg="white")
        top_row.pack(fill="x", pady=(0, 12))
        tk.Label(top_row, text="Партии продукции на контроле", bg="white", font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(top_row, text="Пользователь: Мельничек И. А. (контролёр ОТК)", bg="white", fg="#64748b", font=("Segoe UI", 10, "italic")).pack(side="right")

        filter_row = tk.Frame(body, bg="white")
        filter_row.pack(fill="x", pady=(0, 12))
        tk.Label(filter_row, text="Номер партии:", bg="white").pack(side="left")
        search_var = tk.StringVar()
        ttk.Entry(filter_row, textvariable=search_var, width=22).pack(side="left", padx=(6, 16))
        tk.Label(filter_row, text="Статус:", bg="white").pack(side="left")
        status_var = tk.StringVar(value="Все")
        ttk.Combobox(
            filter_row,
            textvariable=status_var,
            values=["Все", "Зарегистрирована", "На контроле", "Принята", "Забракована"],
            state="readonly",
            width=18,
        ).pack(side="left", padx=(6, 12))

        cols = ("num", "type", "qty", "date", "order", "status")
        tree = ttk.Treeview(body, columns=cols, show="headings", height=11)
        headers = [
            ("num", "№ партии", 120),
            ("type", "Вид продукции", 220),
            ("qty", "Кол-во, шт.", 90),
            ("date", "Дата изготовления", 130),
            ("order", "Заказ", 100),
            ("status", "Статус", 140),
        ]
        for col_id, text, width in headers:
            tree.heading(col_id, text=text)
            tree.column(col_id, width=width, anchor="w")
        tree.pack(fill="both", expand=True, pady=(0, 14))

        def fill_table() -> None:
            tree.delete(*tree.get_children())
            q = search_var.get().strip().lower()
            st_filter = status_var.get()
            for p in self._реестр.получитьВсеПартии():
                st = self._реестр.получитьСтатус(p.номерПартии)
                if q and q not in p.номерПартии.lower():
                    continue
                if st_filter != "Все" and st != st_filter:
                    continue
                tree.insert(
                    "",
                    "end",
                    iid=p.номерПартии,
                    values=(p.номерПартии, p.видПродукции, p.количество, p.датаИзготовления.strftime("%d.%m.%Y"), p.номерЗаказа, st),
                )
            items = tree.get_children()
            if items:
                tree.selection_set(items[0])

        ttk.Button(filter_row, text="Найти", command=fill_table).pack(side="left")
        fill_table()

        btn_row = tk.Frame(body, bg="white")
        btn_row.pack(fill="x")

        tk.Button(
            btn_row,
            text="Зарегистрировать партию",
            bg="#e2e8f0",
            fg="#1e293b",
            font=("Segoe UI", 10),
            padx=14,
            pady=7,
            relief="flat",
            command=self._показатьФормуРегистрации,
        ).pack(side="left", padx=(0, 10))

        def open_selected() -> None:
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Внимание", "Выберите партию в таблице.")
                return
            self.открытьКарточкуПроверки(sel[0])

        tk.Button(
            btn_row,
            text="Открыть карточку проверки",
            bg=PRIMARY_BLUE,
            fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=7,
            relief="flat",
            command=open_selected,
        ).pack(side="left")

        tk.Button(
            btn_row,
            text="Выход",
            bg="#e2e8f0",
            fg="#1e293b",
            font=("Segoe UI", 10),
            padx=18,
            pady=7,
            relief="flat",
            command=self._on_logout,
        ).pack(side="right")

    def _показатьФормуРегистрации(self) -> None:
        _clear_root(self._root)
        self._root.title("Окно проверки — регистрация партии")
        self._root.geometry("680x420")
        _build_header(self._root, "Окно проверки — регистрация партии")

        body = tk.Frame(self._root, bg="white", padx=28, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Новая партия продукции", bg="white", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14)
        )

        tk.Label(body, text="Номер партии:", bg="white").grid(row=1, column=0, sticky="w", pady=6)
        auto_entry = ttk.Entry(body, width=42)
        auto_entry.insert(0, "присваивается автоматически")
        auto_entry.configure(state="disabled")
        auto_entry.grid(row=1, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Вид продукции: *", bg="white").grid(row=2, column=0, sticky="w", pady=6)
        vid_var = tk.StringVar(value="Вал приводной ВП-20")
        ttk.Combobox(
            body,
            textvariable=vid_var,
            values=["Вал приводной ВП-20", "Втулка опорная ВО-8", "Фланец Ф-50", "Шестерня Ш-32"],
            state="readonly",
        ).grid(row=2, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Количество единиц, шт.: *", bg="white").grid(row=3, column=0, sticky="w", pady=6)
        qty_var = tk.StringVar(value="500")
        ttk.Entry(body, textvariable=qty_var).grid(row=3, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Дата изготовления: *", bg="white").grid(row=4, column=0, sticky="w", pady=6)
        date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        ttk.Entry(body, textvariable=date_var).grid(row=4, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Производственный заказ: *", bg="white").grid(row=5, column=0, sticky="w", pady=6)
        order_var = tk.StringVar(value="ЗК-1188")
        ttk.Entry(body, textvariable=order_var).grid(row=5, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Участок производства:", bg="white").grid(row=6, column=0, sticky="w", pady=6)
        self._reg_area_var = tk.StringVar(value="Механический участок № 2")
        ttk.Combobox(
            body,
            textvariable=self._reg_area_var,
            values=["Механический участок № 1", "Механический участок № 2", "Участок зубообработки № 3"],
            state="readonly",
        ).grid(row=6, column=1, sticky="ew", pady=6)

        def save() -> None:
            try:
                qty = int(qty_var.get().strip())
                dt = datetime.strptime(date_var.get().strip(), "%d.%m.%Y").date()
                order = order_var.get().strip()
                if qty <= 0 or not order:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Ошибка", "Проверьте корректность количества, даты (ДД.ММ.ГГГГ) и заказа.")
                return
            self.зарегистрироватьПартию(vid_var.get(), qty, dt, order)

        btn_row = tk.Frame(body, bg="white")
        btn_row.grid(row=7, column=1, sticky="e", pady=(18, 0))
        tk.Button(
            btn_row, text="Сохранить", bg=PRIMARY_BLUE, fg="white", font=("Segoe UI", 10, "bold"),
            width=14, pady=6, relief="flat", command=save
        ).pack(side="left", padx=(0, 10))
        tk.Button(
            btn_row, text="Отмена", bg="#e2e8f0", fg="#1e293b", font=("Segoe UI", 10),
            width=12, pady=6, relief="flat", command=self.показатьСписокПартий
        ).pack(side="left")

        body.columnconfigure(1, weight=1)

    def _показатьКарточкуПроверки(self, показать_заключение: bool = False) -> None:
        _clear_root(self._root)
        self._root.title("Окно проверки — карточка проверки")
        self._root.geometry("980x600")
        _build_header(self._root, "Окно проверки — карточка проверки")

        body = tk.Frame(self._root, bg="white", padx=20, pady=16)
        body.pack(fill="both", expand=True)

        p = self._текущаяПартия
        assert p is not None

        tk.Label(body, text="Карточка проверки партии", bg="white", font=("Segoe UI", 14, "bold")).pack(anchor="w")

        info = tk.LabelFrame(body, text="Партия", bg="white", padx=12, pady=8)
        info.pack(fill="x", pady=(8, 10))
        tk.Label(
            info,
            text=f"№ {p.номерПартии} · {p.видПродукции} · {p.количество} шт. · изготовлена {p.датаИзготовления.strftime('%d.%m.%Y')}",
            bg="white", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        tk.Label(info, text=f"Заказ {p.номерЗаказа} · {p.участок}", bg="white", fg="#64748b").pack(anchor="w")

        meth_frame = tk.LabelFrame(body, text="Методика контроля", bg="white", padx=12, pady=8)
        meth_frame.pack(fill="x", pady=(0, 12))

        meth_labels = [f"{m.код} {m.наименование} ({m.стандарт})" for m in self._доступныеМетодики]
        selected_idx = 0
        if self._текущаяПроверка is not None:
            for i, m in enumerate(self._доступныеМетодики):
                if m.код == self._текущаяПроверка._методика.код:
                    selected_idx = i
                    break

        meth_var = tk.StringVar(value=meth_labels[selected_idx] if meth_labels else "")
        meth_combo = ttk.Combobox(meth_frame, textvariable=meth_var, values=meth_labels, state="readonly", width=70)
        meth_combo.pack(side="left", fill="x", expand=True, padx=(0, 12))

        def on_select_method() -> None:
            idx = meth_combo.current()
            if idx >= 0:
                self.выбратьМетодику(self._доступныеМетодики[idx])

        tk.Button(
            meth_frame, text="Выбрать методику", bg="#e2e8f0", fg="#1e293b",
            padx=12, pady=4, relief="flat", command=on_select_method
        ).pack(side="left")

        table_frame = tk.Frame(body, bg="white")
        table_frame.pack(fill="x", pady=(4, 12))

        is_conclusion = bool(показать_заключение and self._последнийРезультат is not None)
        if is_conclusion:
            headers = ["Параметр", "Номинал", "Допуск", "Измерено", "Отклонение", "Результат"]
        else:
            headers = ["Параметр", "Номинал", "Допуск", "Измерено", "Ед. изм."]

        for col, h in enumerate(headers):
            tk.Label(
                table_frame, text=h, bg="#dbeafe", font=("Segoe UI", 10, "bold"),
                padx=8, pady=6, relief="solid", bd=1
            ).grid(row=0, column=col, sticky="nsew")

        tol = self._текущаяПроверка._методика.допустимоеОтклонение if self._текущаяПроверка else 0.021
        if self._текущаяПроверка and self._текущаяПроверка._значения:
            vals_src = [f"{v:g}" for v in self._текущаяПроверка._значения]
        else:
            vals_src = list(self._измеренныеСтроки)

        while len(vals_src) < 3:
            vals_src.append("0")

        rows_spec = [
            ("Диаметр шейки вала", "20,000", f"± {tol:g}", vals_src[0], "мм"),
            ("Длина вала", "180,0", "± 0,5", vals_src[1], "мм"),
            ("Шероховатость Ra", "—", "не более 1,6", vals_src[2], "мкм"),
        ]
        entries: list[tk.StringVar] = []

        for r_idx, (param, nom, dop, val, unit) in enumerate(rows_spec, start=1):
            tk.Label(table_frame, text=param, bg="white", anchor="w", padx=8, pady=6, relief="solid", bd=1).grid(
                row=r_idx, column=0, sticky="nsew"
            )
            tk.Label(table_frame, text=nom, bg="white", padx=8, pady=6, relief="solid", bd=1).grid(
                row=r_idx, column=1, sticky="nsew"
            )
            tk.Label(table_frame, text=dop, bg="white", padx=8, pady=6, relief="solid", bd=1).grid(
                row=r_idx, column=2, sticky="nsew"
            )

            if is_conclusion:
                tk.Label(
                    table_frame, text=val, bg="white", fg="#0f172a",
                    font=("Segoe UI", 10, "bold"), padx=8, pady=6, relief="solid", bd=1
                ).grid(row=r_idx, column=3, sticky="nsew")

                res = self._последнийРезультат
                assert res is not None
                dev_text = res.отклоненияПоСтрокам[r_idx - 1] if r_idx - 1 < len(res.отклоненияПоСтрокам) else "—"
                st_text = res.статусыПоСтрокам[r_idx - 1] if r_idx - 1 < len(res.статусыПоСтрокам) else "в допуске"
                is_bad = st_text == "вне допуска"

                tk.Label(
                    table_frame,
                    text=dev_text,
                    bg="white",
                    fg=DANGER_RED if is_bad else "#1e293b",
                    font=("Segoe UI", 10, "bold" if is_bad else "normal"),
                    padx=8,
                    pady=6,
                    relief="solid",
                    bd=1,
                ).grid(row=r_idx, column=4, sticky="nsew")

                tk.Label(
                    table_frame,
                    text=st_text,
                    bg="white",
                    fg=DANGER_RED if is_bad else "#15803d",
                    font=("Segoe UI", 10, "bold"),
                    padx=8,
                    pady=6,
                    relief="solid",
                    bd=1,
                ).grid(row=r_idx, column=5, sticky="nsew")
            else:
                v = tk.StringVar(value=val)
                entries.append(v)
                ent = ttk.Entry(table_frame, textvariable=v, width=12)
                if self._текущаяПроверка is None:
                    ent.configure(state="disabled")
                ent.grid(row=r_idx, column=3, sticky="nsew", padx=2, pady=2)

                tk.Label(table_frame, text=unit, bg="white", padx=8, pady=6, relief="solid", bd=1).grid(
                    row=r_idx, column=4, sticky="nsew"
                )

        for c in range(len(headers)):
            table_frame.columnconfigure(c, weight=1)

        if is_conclusion and self._последнийРезультат is not None:
            res = self._последнийРезультат
            if res.соответствует:
                bg_box, fg_box = "#dcfce7", "#166534"
                msg = "Заключение: партия СООТВЕТСТВУЕТ установленным допускам.\nОтклонений от допусков не выявлено."
            else:
                bg_box, fg_box = ERR_BG, "#7f1d1d"
                deviations_block = "\n".join(res.отклонения)
                msg = (
                    "Заключение: партия НЕ СООТВЕТСТВУЕТ установленным допускам.\n"
                    f"{deviations_block}"
                )

            tk.Label(
                body, text=msg, bg=bg_box, fg=fg_box, justify="left", anchor="w",
                padx=12, pady=10, relief="solid", bd=1, font=("Segoe UI", 10)
            ).pack(fill="x", pady=(0, 12))

        btn_row = tk.Frame(body, bg="white")
        btn_row.pack(fill="x", pady=(6, 0))

        def submit_measurements() -> None:
            raw_vals = [v.get().strip() for v in entries]
            self._измеренныеСтроки = raw_vals
            try:
                vals = [float(item.replace(",", ".")) for item in raw_vals]
            except ValueError:
                messagebox.showerror("Ошибка ввода", "Введите корректные числовые значения измерений.")
                return
            self.ввестиРезультатыИзмерений(vals)

        if not is_conclusion:
            tk.Button(
                btn_row, text="Сформировать заключение", bg=PRIMARY_BLUE, fg="white",
                font=("Segoe UI", 10, "bold"), padx=16, pady=7, relief="flat",
                state="normal" if self._текущаяПроверка else "disabled",
                command=submit_measurements,
            ).pack(side="left")
        else:
            res = self._последнийРезультат
            assert res is not None
            tk.Button(
                btn_row, text="Оформить акт о несоответствии", bg=DANGER_RED, fg="white",
                font=("Segoe UI", 10, "bold"), padx=14, pady=7, relief="flat",
                state="normal" if not res.соответствует else "disabled",
                command=self._показатьФормуАкта,
            ).pack(side="left", padx=(0, 10))

            def finish_ok() -> None:
                self._реестр.установитьСтатус(p.номерПартии, "Принята")
                self.показатьСписокПартий()

            tk.Button(
                btn_row, text="Завершить проверку", bg="#15803d" if res.соответствует else "#e2e8f0",
                fg="white" if res.соответствует else "#64748b",
                font=("Segoe UI", 10, "bold"), padx=14, pady=7, relief="flat",
                state="normal" if res.соответствует else "disabled",
                command=finish_ok,
            ).pack(side="left")

        tk.Button(
            btn_row, text="Закрыть карточку", bg="#e2e8f0", fg="#1e293b",
            font=("Segoe UI", 10), padx=14, pady=7, relief="flat",
            command=self.показатьСписокПартий,
        ).pack(side="right")

    def _показатьФормуАкта(self) -> None:
        _clear_root(self._root)
        self._root.title("Окно проверки — акт о несоответствии")
        self._root.geometry("700x500")
        _build_header(self._root, "Окно проверки — акт о несоответствии")

        body = tk.Frame(self._root, bg="white", padx=28, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Акт о несоответствии", bg="white", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14)
        )

        pr = self._текущаяПроверка
        assert pr is not None

        tk.Label(body, text="Проверка:", bg="white").grid(row=1, column=0, sticky="w", pady=6)
        pr_info = ttk.Entry(body, width=44)
        pr_info.insert(0, f"{pr._номерПроверки} · партия {pr._партия.номерПартии}")
        pr_info.configure(state="disabled")
        pr_info.grid(row=1, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Вид дефекта: *", bg="white").grid(row=2, column=0, sticky="w", pady=6)
        defect_var = tk.StringVar(value="Размер вне допуска")
        ttk.Combobox(
            body,
            textvariable=defect_var,
            values=["Размер вне допуска", "Трещина поверхности", "Отклонение твёрдости", "Дефект покрытия"],
            state="readonly",
        ).grid(row=2, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Критичность: *", bg="white").grid(row=3, column=0, sticky="w", pady=6)
        crit_var = tk.StringVar(value="высокая")
        crit_frame = tk.Frame(body, bg="white")
        crit_frame.grid(row=3, column=1, sticky="w", pady=6)
        for val in ("низкая", "средняя", "высокая"):
            tk.Radiobutton(crit_frame, text=val, variable=crit_var, value=val, bg="white").pack(side="left", padx=(0, 14))

        tk.Label(body, text="Описание:", bg="white").grid(row=4, column=0, sticky="nw", pady=6)
        desc_text = tk.Text(body, height=4, width=44, font=("Segoe UI", 10))
        if self._последнийРезультат and self._последнийРезультат.отклонения:
            desc_text.insert("1.0", "\n".join(self._последнийРезультат.отклонения))
        desc_text.grid(row=4, column=1, sticky="ew", pady=6)

        tk.Label(body, text="Ответственный:", bg="white").grid(row=5, column=0, sticky="w", pady=6)
        resp_entry = ttk.Entry(body)
        resp_entry.insert(0, "назначается системой автоматически")
        resp_entry.configure(state="disabled")
        resp_entry.grid(row=5, column=1, sticky="ew", pady=6)

        tk.Label(
            body,
            text="После регистрации акта уведомление автоматически отправляется мастеру линии.",
            bg="white", fg="#64748b", font=("Segoe UI", 9)
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(10, 14))

        btn_row = tk.Frame(body, bg="white")
        btn_row.grid(row=7, column=1, sticky="e")

        tk.Button(
            btn_row,
            text="Зарегистрировать акт",
            bg=PRIMARY_BLUE,
            fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=6,
            relief="flat",
            command=lambda: self.заполнитьАкт(
                defect_var.get(),
                crit_var.get(),
                desc_text.get("1.0", "end").strip(),
            ),
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            btn_row, text="Отмена", bg="#e2e8f0", fg="#1e293b",
            font=("Segoe UI", 10), padx=14, pady=6, relief="flat",
            command=lambda: self._показатьКарточкуПроверки(показать_заключение=True),
        ).pack(side="left")

        body.columnconfigure(1, weight=1)


class ОкноУведомлений:
    """<<UI>> Окно мастера производственной линии."""

    def __init__(
        self,
        root: tk.Tk,
        уведомления: СервисУведомлений,
        отчётность: СервисОтчётности,
        on_logout: Callable[[], None],
    ) -> None:
        self._root = root
        self._уведомления: СервисУведомлений = уведомления
        self._отчётность: СервисОтчётности = отчётность
        self._on_logout = on_logout
        self._выбранныйАкт: Несоответствие | None = None

    def открытьУведомления(self) -> None:
        _clear_root(self._root)
        self._root.title("Система контроля качества продукции — Окно уведомлений")
        self._root.geometry("920x560")
        self._root.configure(bg="white")

        _build_header(self._root, "Система контроля качества продукции — Окно уведомлений")

        body = tk.Frame(self._root, bg="white", padx=20, pady=16)
        body.pack(fill="both", expand=True)

        top_row = tk.Frame(body, bg="white")
        top_row.pack(fill="x", pady=(0, 12))
        tk.Label(top_row, text="Уведомления о критичных отклонениях", bg="white", font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(top_row, text="Пользователь: Петров С. В. (мастер линии)", bg="white", fg="#64748b", font=("Segoe UI", 10, "italic")).pack(side="right")

        акты = self._уведомления.получитьУведомления("мастер линии")
        акты_по_номеру = {a.номерАкта: a for a in акты}

        cols = ("date", "act", "batch", "defect", "crit", "status")
        tree = ttk.Treeview(body, columns=cols, show="headings", height=7)
        for cid, txt, w in [
            ("date", "Дата", 110),
            ("act", "Акт", 110),
            ("batch", "Партия", 120),
            ("defect", "Вид дефекта", 200),
            ("crit", "Критичность", 110),
            ("status", "Статус", 140),
        ]:
            tree.heading(cid, text=txt)
            tree.column(cid, width=w, anchor="w")
        tree.pack(fill="x", pady=(0, 14))

        for a in акты:
            batch_num = a._проверка._партия.номерПартии if a._проверка else "—"
            st = self._уведомления.получитьСтатусУведомления(a.номерАкта)
            tree.insert(
                "", "end", iid=a.номерАкта,
                values=(a.датаАкта.strftime("%d.%m.%Y"), a.номерАкта, batch_num, a.видДефекта, a.критичность, st),
            )

        details_box = tk.LabelFrame(body, text="Подробности акта о несоответствии", bg="white", padx=14, pady=10)
        details_box.pack(fill="both", expand=True, pady=(0, 14))
        details_lbl = tk.Label(details_box, text="Выберите уведомление в списке выше.", bg="white", justify="left", anchor="nw")
        details_lbl.pack(fill="both", expand=True)

        def on_select(_event: object = None) -> None:
            sel = tree.selection()
            if not sel:
                return
            акт = акты_по_номеру.get(sel[0])
            self._выбранныйАкт = акт
            if акт is None:
                return
            details_box.config(text=f"Акт о несоответствии {акт.номерАкта}")
            batch_txt = (
                f"{акт._проверка._партия.номерПартии}, {акт._проверка._партия.видПродукции}, "
                f"{акт._проверка._партия.количество} шт., {акт._проверка._партия.участок}"
                if акт._проверка
                else "Сведения о партии отсутствуют"
            )
            desc_val = акт.описание if акт.описание else "Не указано"
            details_lbl.config(
                text=(
                    f"Партия: {batch_txt}\n"
                    f"Дефект: {акт.видДефекта}\n"
                    f"Критичность: {акт.критичность} · Ответственный за устранение: {акт.ответственный}\n"
                    f"Описание: {desc_val}\n"
                    f"Дата оформления акта: {акт.датаАкта.strftime('%d.%m.%Y')}"
                )
            )

        tree.bind("<<TreeviewSelect>>", on_select)
        if акты:
            tree.selection_set(акты[0].номерАкта)
            on_select()

        btn_row = tk.Frame(body, bg="white")
        btn_row.pack(fill="x")

        def decide(stop_line: bool) -> None:
            if self._выбранныйАкт is None:
                messagebox.showwarning("Внимание", "Сначала выберите уведомление.")
                return
            self.принятьРешение(self._выбранныйАкт, stop_line)

        tk.Button(
            btn_row, text="Приостановить выпуск", bg=DANGER_RED, fg="white",
            font=("Segoe UI", 10, "bold"), padx=14, pady=7, relief="flat",
            command=lambda: decide(True),
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            btn_row, text="Продолжить работу линии", bg="#e2e8f0", fg="#1e293b",
            font=("Segoe UI", 10), padx=14, pady=7, relief="flat",
            command=lambda: decide(False),
        ).pack(side="left")

        tk.Button(
            btn_row, text="Выйти из системы", bg="#e2e8f0", fg="#1e293b",
            font=("Segoe UI", 10), padx=16, pady=7, relief="flat",
            command=self._on_logout,
        ).pack(side="right")

    def принятьРешение(self, акт: Несоответствие, приостановитьВыпуск: bool) -> None:
        self._отчётность.зарегистрироватьРешение(акт, приостановитьВыпуск)
        self._уведомления.отметитьРешённым(акт.номерАкта)
        текст = "Выпуск приостановлен, партия изолирована." if приостановитьВыпуск else "Работа производственной линии продолжена."
        messagebox.showinfo("Решение зарегистрировано", f"По акту {акт.номерАкта}: {текст}")
        self.открытьУведомления()