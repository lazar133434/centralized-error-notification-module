from typing import Callable, List
from src.dispatcher import NotificationDispatcher
from src.models import ErrorContext
from src.rate_limiter import RateLimiter
from src.sanitizer import Sanitizer


class ErrorService:
    def __init__(self, dispatcher: NotificationDispatcher, rate_limiter: RateLimiter):
        self.dispatcher = dispatcher
        self.rate_limiter = rate_limiter
        self._observers: List[Callable[[ErrorContext], None]] = []

    def subscribe(self, observer: Callable[[ErrorContext], None]) -> None:
        self._observers.append(observer)

    def handle_error(self, context: ErrorContext) -> dict:
        context.technical_details = Sanitizer.sanitize(context.technical_details)

        for observer in self._observers:
            observer(context)

        ui_response = (
            context.user_message
            if context.recoverable
            else "Операция временно недоступна. Мы уже работаем над устранением."
        )

        if not self.rate_limiter.should_allow(context.signature):
            return {
                "status": "deduplicated",
                "ui_message": ui_response,
                "delivery_log": "[DEDUPLICATED] Повторное уведомление подавлено RateLimiter",
                "sanitized_details": context.technical_details,
            }

        delivery_log = self.dispatcher.dispatch(context)
        return {
            "status": "processed",
            "ui_message": ui_response,
            "delivery_log": delivery_log,
            "sanitized_details": context.technical_details,
        }
