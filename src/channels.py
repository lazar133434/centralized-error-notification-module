from abc import ABC, abstractmethod
import json
from datetime import datetime
from src.models import ErrorContext


class ChannelAdapter(ABC):
    @abstractmethod
    def send(self, context: ErrorContext) -> str:
        pass


class SlackAdapter(ChannelAdapter):
    def __init__(self, webhook_url: str, simulate_failure: bool = False):
        self.webhook_url = webhook_url
        self.simulate_failure = simulate_failure

    def send(self, context: ErrorContext) -> str:
        if self.simulate_failure:
            raise ConnectionError("Slack API недоступен (ошибка соединения)")
        msg = f"[SLACK -> {self.webhook_url}] [{context.severity.value}] {context.component}: {context.technical_details}"
        print(msg)
        return msg


class EmailAdapter(ChannelAdapter):
    def __init__(self, recipient: str, simulate_failure: bool = False):
        self.recipient = recipient
        self.simulate_failure = simulate_failure

    def send(self, context: ErrorContext) -> str:
        if self.simulate_failure:
            raise ConnectionError("SMTP сервер недоступен")
        msg = f"[EMAIL -> {self.recipient}] [{context.severity.value}] {context.component}: {context.technical_details}"
        print(msg)
        return msg


class LocalFileFallbackAdapter(ChannelAdapter):
    def __init__(self, filepath: str = "fallback_errors.json"):
        self.filepath = filepath

    def send(self, context: ErrorContext) -> str:
        record = {
            "timestamp": datetime.fromtimestamp(context.timestamp).isoformat(),
            "component": context.component,
            "operation": context.operation,
            "severity": context.severity.value,
            "details": context.technical_details,
            "recoverable": context.recoverable,
        }
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = []
        data.append(record)
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        msg = f"[FALLBACK -> {self.filepath}] Записано резервное уведомление"
        print(msg)
        return msg
