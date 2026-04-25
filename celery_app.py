from celery import Celery
from celery.schedules import crontab


celery_app = Celery(
    "placement_portal",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
    include=["tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "daily-print-message": {
            "task": "tasks.daily_scheduled_task",
            "schedule": crontab(hour=0, minute=0),
        },
        "monthly-report-print-message": {
            "task": "tasks.monthly_report_task",
            "schedule": crontab(day_of_month="1", hour=0, minute=0),
        },
    },
)
