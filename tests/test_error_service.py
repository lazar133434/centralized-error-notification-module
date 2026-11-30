import os
import unittest
from src.channels import EmailAdapter, LocalFileFallbackAdapter, SlackAdapter
from src.dispatcher import NotificationDispatcher
from src.error_service import ErrorService
from src.models import ErrorContext, Severity
from src.rate_limiter import RateLimiter


class TestErrorService(unittest.TestCase):
    def setUp(self):
        self.fallback_file = "test_fallback.json"
        if os.path.exists(self.fallback_file):
            os.remove(self.fallback_file)

        self.slack = SlackAdapter("https://hooks.slack.com/test")
        self.email = EmailAdapter("devops@company.ru")
        self.fallback = LocalFileFallbackAdapter(self.fallback_file)
        self.dispatcher = NotificationDispatcher(self.slack, self.email, self.fallback)
        self.limiter = RateLimiter(window_seconds=60)
        self.service = ErrorService(self.dispatcher, self.limiter)

    def tearDown(self):
        if os.path.exists(self.fallback_file):
            os.remove(self.fallback_file)

    def test_sanitization_and_critical_delivery(self):
        audit_log = []
        self.service.subscribe(lambda ctx: audit_log.append(ctx))

        ctx = ErrorContext(
            operation="process_payment",
            component="BillingService",
            severity=Severity.CRITICAL,
            technical_details="Auth failed with token=secret_abc123 for user@example.com",
            user_message="Ошибка оплаты",
            recoverable=False,
        )
        result = self.service.handle_error(ctx)

        self.assertEqual(result["status"], "processed")
        self.assertEqual(len(audit_log), 1)
        self.assertNotIn("secret_abc123", audit_log[0].technical_details)
        self.assertNotIn("user@example.com", audit_log[0].technical_details)
        self.assertIn("временно недоступна", result["ui_message"])

    def test_deduplication_suppresses_storm(self):
        ctx1 = ErrorContext("sync", "Worker", Severity.WARNING, "Retry limit", "Подождите", True)
        ctx2 = ErrorContext("sync", "Worker", Severity.WARNING, "Retry limit", "Подождите", True)

        res1 = self.service.handle_error(ctx1)
        res2 = self.service.handle_error(ctx2)

        self.assertEqual(res1["status"], "processed")
        self.assertEqual(res2["status"], "deduplicated")

    def test_fallback_on_channel_failure(self):
        broken_slack = SlackAdapter("https://hooks.slack.com/test", simulate_failure=True)
        dispatcher = NotificationDispatcher(broken_slack, self.email, self.fallback)
        service = ErrorService(dispatcher, RateLimiter(60))

        ctx = ErrorContext("db_connect", "CoreDB", Severity.CRITICAL, "Timeout", "Ошибка БД", False)
        result = service.handle_error(ctx)

        self.assertEqual(result["status"], "processed")
        self.assertTrue(os.path.exists(self.fallback_file))


if __name__ == "__main__":
    unittest.main()
