import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from src.channels import EmailAdapter, LocalFileFallbackAdapter, SlackAdapter
from src.dispatcher import NotificationDispatcher
from src.error_service import ErrorService
from src.models import ErrorContext, Severity
from src.rate_limiter import RateLimiter


class ErrorMonitorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Модуль централизованной обработки ошибок и уведомлений")
        self.root.geometry("1020x680")
        self.root.minsize(920, 620)
        self.root.configure(bg="#f4f6f9")

        # Инициализация компонентов ядра
        self.slack_adapter = SlackAdapter("https://hooks.slack.com/services/PROD-ALERT")
        self.email_adapter = EmailAdapter("admin-team@company.ru")
        self.fallback_adapter = LocalFileFallbackAdapter("fallback_errors.json")
        self.dispatcher = NotificationDispatcher(
            self.slack_adapter, self.email_adapter, self.fallback_adapter
        )
        self.rate_limiter = RateLimiter(window_seconds=30)
        self.service = ErrorService(self.dispatcher, self.rate_limiter)

        self.audit_records = []
        self.service.subscribe(self._on_audit_event)

        self._setup_styles()
        self._build_ui()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#f4f6f9")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("Header.TLabel", background="#1e293b", foreground="#ffffff", font=("Segoe UI", 13, "bold"))
        style.configure("SubHeader.TLabel", background="#ffffff", foreground="#1e293b", font=("Segoe UI", 10, "bold"))
        style.configure("Field.TLabel", background="#ffffff", foreground="#334155", font=("Segoe UI", 9))
        style.configure("Primary.TButton", font=("Segoe UI", 9, "bold"), padding=6)
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=26)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _build_ui(self):
        # Верхняя панель
        top_bar = tk.Frame(self.root, bg="#1e293b", height=52)
        top_bar.pack(fill="x")
        top_bar.pack_propagate(False)
        ttk.Label(
            top_bar,
            text="  Централизованный модуль обработки ошибок и маршрутизации уведомлений",
            style="Header.TLabel",
        ).pack(side="left", pady=12, padx=10)

        # Основной контейнер
        main_container = ttk.Frame(self.root, padding=14)
        main_container.pack(fill="both", expand=True)

        # Левая колонка: Генератор событий + Настройки отказоустойчивости
        left_col = ttk.Frame(main_container, width=360)
        left_col.pack(side="left", fill="y", padx=(0, 12))
        left_col.pack_propagate(False)

        form_card = ttk.Frame(left_col, style="Card.TFrame", padding=14)
        form_card.pack(fill="x", pady=(0, 12))

        ttk.Label(form_card, text="1. Имитация сбоя в системе", style="SubHeader.TLabel").pack(anchor="w", pady=(0, 10))

        # Компонент
        ttk.Label(form_card, text="Модуль / Компонент:", style="Field.TLabel").pack(anchor="w")
        self.component_var = tk.StringVar(value="BillingService")
        component_cb = ttk.Combobox(
            form_card,
            textvariable=self.component_var,
            values=["BillingService", "AuthGateway", "DatabasePool", "ReportGenerator", "NotificationWorker"],
            state="readonly",
        )
        component_cb.pack(fill="x", pady=(2, 8))

        # Операция
        ttk.Label(form_card, text="Операция:", style="Field.TLabel").pack(anchor="w")
        self.operation_var = tk.StringVar(value="process_payment")
        ttk.Entry(form_card, textvariable=self.operation_var).pack(fill="x", pady=(2, 8))

        # Уровень критичности
        ttk.Label(form_card, text="Уровень критичности (Severity):", style="Field.TLabel").pack(anchor="w")
        self.severity_var = tk.StringVar(value="CRITICAL")
        severity_cb = ttk.Combobox(
            form_card,
            textvariable=self.severity_var,
            values=["CRITICAL", "WARNING", "INFO"],
            state="readonly",
        )
        severity_cb.pack(fill="x", pady=(2, 8))

        # Технические детали (с поддержкой теста санитизации)
        ttk.Label(form_card, text="Технические детали (проверка санитизации):", style="Field.TLabel").pack(anchor="w")
        self.details_var = tk.StringVar(
            value="Ошибка авторизации: token=secret_9981 для клиента user@mail.ru"
        )
        ttk.Entry(form_card, textvariable=self.details_var).pack(fill="x", pady=(2, 8))

        # Сообщение для пользователя
        ttk.Label(form_card, text="Сообщение для пользователя (UI):", style="Field.TLabel").pack(anchor="w")
        self.user_msg_var = tk.StringVar(value="Не удалось провести платеж. Повторите попытку.")
        ttk.Entry(form_card, textvariable=self.user_msg_var).pack(fill="x", pady=(2, 8))

        # Флаг Recoverable
        self.recoverable_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            form_card,
            text="Восстановимый сбой (Recoverable = True)",
            variable=self.recoverable_var,
            bg="#ffffff",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 10))

        ttk.Button(
            form_card,
            text="▶ Отправить ошибку в ErrorService",
            style="Primary.TButton",
            command=self._trigger_error,
        ).pack(fill="x")

        # Карточка управления каналами и RateLimiter
        ctrl_card = ttk.Frame(left_col, style="Card.TFrame", padding=14)
        ctrl_card.pack(fill="both", expand=True)

        ttk.Label(ctrl_card, text="2. Отказоустойчивость и фильтрация", style="SubHeader.TLabel").pack(anchor="w", pady=(0, 8))

        self.slack_fail_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            ctrl_card,
            text="Имитировать отказ Slack (переход на Fallback)",
            variable=self.slack_fail_var,
            command=self._toggle_channel_failures,
            bg="#ffffff",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=2)

        self.email_fail_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            ctrl_card,
            text="Имитировать отказ Email (переход на Fallback)",
            variable=self.email_fail_var,
            command=self._toggle_channel_failures,
            bg="#ffffff",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 10))

        ttk.Button(
            ctrl_card,
            text="Сбросить окно дедупликации (RateLimiter)",
            command=self._reset_rate_limiter,
        ).pack(fill="x", pady=(0, 6))

        ttk.Button(
            ctrl_card,
            text="Очистить журнал событий",
            command=self._clear_logs,
        ).pack(fill="x")

        # Правая колонка: Результат последней обработки + Журнал аудита
        right_col = ttk.Frame(main_container)
        right_col.pack(side="left", fill="both", expand=True)

        # Блок результата последней операции
        res_card = ttk.Frame(right_col, style="Card.TFrame", padding=14)
        res_card.pack(fill="x", pady=(0, 12))

        ttk.Label(res_card, text="Результат последней маршрутизации и ответ клиенту", style="SubHeader.TLabel").pack(anchor="w", pady=(0, 8))

        self.status_label = tk.Label(
            res_card, text="Статус: Ожидание события...", bg="#ffffff", fg="#475569", font=("Segoe UI", 9, "bold"), anchor="w"
        )
        self.status_label.pack(fill="x", pady=2)

        self.ui_msg_label = tk.Label(
            res_card, text="Ответ для UI пользователя: —", bg="#ffffff", fg="#0f172a", font=("Segoe UI", 9), anchor="w", wraplength=580, justify="left"
        )
        self.ui_msg_label.pack(fill="x", pady=2)

        self.delivery_label = tk.Label(
            res_card, text="Канал доставки: —", bg="#ffffff", fg="#0369a1", font=("Segoe UI", 9), anchor="w", wraplength=580, justify="left"
        )
        self.delivery_label.pack(fill="x", pady=2)

        # Таблица журнала аудита (Observer)
        log_card = ttk.Frame(right_col, style="Card.TFrame", padding=14)
        log_card.pack(fill="both", expand=True)

        ttk.Label(log_card, text="Журнал аудита подписчиков (Паттерн Observer — после санитизации)", style="SubHeader.TLabel").pack(anchor="w", pady=(0, 8))

        columns = ("time", "severity", "component", "operation", "details")
        self.tree = ttk.Treeview(log_card, columns=columns, show="headings")
        self.tree.heading("time", text="Время")
        self.tree.heading("severity", text="Уровень")
        self.tree.heading("component", text="Компонент")
        self.tree.heading("operation", text="Операция")
        self.tree.heading("details", text="Очищенные технические детали")

        self.tree.column("time", width=75, anchor="center")
        self.tree.column("severity", width=85, anchor="center")
        self.tree.column("component", width=115)
        self.tree.column("operation", width=115)
        self.tree.column("details", width=230)

        scrollbar = ttk.Scrollbar(log_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _toggle_channel_failures(self):
        self.slack_adapter.simulate_failure = self.slack_fail_var.get()
        self.email_adapter.simulate_failure = self.email_fail_var.get()

    def _reset_rate_limiter(self):
        self.rate_limiter.reset()
        messagebox.showinfo("RateLimiter", "Окно подавления повторов сброшено. Следующее уведомление будет отправлено.")

    def _clear_logs(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.audit_records.clear()

    def _on_audit_event(self, context: ErrorContext):
        time_str = datetime.fromtimestamp(context.timestamp).strftime("%H:%M:%S")
        self.tree.insert(
            "",
            0,
            values=(
                time_str,
                context.severity.value,
                context.component,
                context.operation,
                context.technical_details,
            ),
        )

    def _trigger_error(self):
        component = self.component_var.get().strip() or "UnknownModule"
        operation = self.operation_var.get().strip() or "unknown_op"
        severity = Severity[self.severity_var.get()]
        details = self.details_var.get().strip()
        user_msg = self.user_msg_var.get().strip()
        recoverable = self.recoverable_var.get()

        ctx = ErrorContext(
            operation=operation,
            component=component,
            severity=severity,
            technical_details=details,
            user_message=user_msg,
            recoverable=recoverable,
        )
        result = self.service.handle_error(ctx)

        if result["status"] == "deduplicated":
            self.status_label.config(text="Статус: DEDUPLICATED (повтор подавлен RateLimiter)", fg="#b45309")
        else:
            self.status_label.config(text="Статус: PROCESSED (успешно обработано)", fg="#15803d")

        self.ui_msg_label.config(text=f"Ответ для UI пользователя: {result['ui_message']}")
        self.delivery_label.config(text=f"Канал доставки: {result['delivery_log']}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ErrorMonitorApp(root)
    root.mainloop()
