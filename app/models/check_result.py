from app.db.base import Base
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Integer, SmallInteger, BigInteger, Text, CheckConstraint, DateTime, ForeignKey, Enum, Boolean, Index
from datetime import datetime

class CheckResult(Base):
    # Failure types
    failure_types = [
        "CONNECTION_ERROR", "TIMEOUT",
        "STATUS_CODE_MISMATCH", "DNS_ERROR",
        "SSL_ERROR", "NETWORK_ERROR", "BODY_MISMATCH"
                     ]
    
    __tablename__ = "check_results"
    id: Mapped[int] = mapped_column(BigInteger, primary_key = True)
    monitor_id: Mapped[int]  = mapped_column(ForeignKey("monitors.id", ondelete = "cascade"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone = True))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone = True))
    duration_ms: Mapped[int] = mapped_column(Integer)
    status_code: Mapped[int | None] = mapped_column(SmallInteger, nullable = True)
    is_successful: Mapped[bool] = mapped_column(Boolean)
    failure_type: Mapped[str | None] = mapped_column(Enum(*failure_types, name = "failure_type"), nullable = True)
    expected_status_code: Mapped[int] = mapped_column(SmallInteger)
    timeout_seconds: Mapped[int] = mapped_column(SmallInteger)
    checked_url: Mapped[str] = mapped_column(Text)



    __table_args__ = (
        Index("idx_monitor_check_date", "monitor_id", "checked_at"),
        CheckConstraint(
            "duration_ms >= 0",
            name = "ck_check_results_duration_greq_zero"
        ),
        CheckConstraint(
            "completed_at >= checked_at",
            name = "ck_check_results_completed_at_after_checked_at"
        ),
        CheckConstraint(
            "timeout_seconds >= 1",
            name = "ck_check_results_timeout_greq_one"
        ),
        CheckConstraint(
            "expected_status_code > 199 AND expected_status_code < 600",
            name = "ck_check_results_expected_status_code_within_range"
        ),
        CheckConstraint(
            "status_code >= 100 AND status_code < 600",
            name = "ck_check_results_status_code_within_range"
        ),
        CheckConstraint(
            "(is_successful AND failure_type IS NULL) OR (NOT is_successful AND failure_type IS NOT NULL)",
            name = "ck_check_results_check_is_successful_and_failure_type"
        ),
        CheckConstraint(
            "(NOT is_successful) OR (status_code IS NOT NULL AND status_code = expected_status_code)",
            name = "ck_check_results_unexpected_status_code"
        ),
        CheckConstraint(
            "(LENGTH(TRIM(checked_url))) > 0",
            name = "ck_check_results_check_url"
        )

    )