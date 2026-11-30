from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import time


class Severity(Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class ErrorContext:
    operation: str
    component: str
    severity: Severity
    technical_details: str
    user_message: str
    recoverable: bool = True
    timestamp: float = field(default_factory=time.time)
    signature: Optional[str] = None

    def __post_init__(self):
        if not self.signature:
            self.signature = f"{self.component}:{self.operation}:{self.severity.value}"
