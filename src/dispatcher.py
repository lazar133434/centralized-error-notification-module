from src.channels import ChannelAdapter
from src.models import ErrorContext, Severity


class NotificationDispatcher:
    def __init__(
        self,
        critical_channel: ChannelAdapter,
        warning_channel: ChannelAdapter,
        fallback_channel: ChannelAdapter,
    ):
        self.critical_channel = critical_channel
        self.warning_channel = warning_channel
        self.fallback_channel = fallback_channel

    def dispatch(self, context: ErrorContext) -> str:
        if context.severity == Severity.INFO:
            return "[INFO] Только локальный журнал (без отправки уведомлений)"

        primary = (
            self.critical_channel
            if context.severity == Severity.CRITICAL
            else self.warning_channel
        )
        try:
            return primary.send(context)
        except Exception as exc:
            fallback_res = self.fallback_channel.send(context)
            return f"Сбой основного канала ({exc}) -> {fallback_res}"
