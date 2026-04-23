"""
Celery Beat periodic task schedule.
Add to settings.py: from .celery_schedule import CELERY_BEAT_SCHEDULE
"""
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    # Send event reminders 24h before (runs every 30 min)
    'send-event-reminders-24h': {
        'task': 'notifications.tasks.send_event_reminder_emails',
        'schedule': crontab(minute='*/30'),
        'args': (24,),
    },
    # Generate daily revenue report at 01:00
    'daily-revenue-report': {
        'task': 'notifications.tasks.generate_daily_revenue_report',
        'schedule': crontab(hour=1, minute=0),
    },
    # Process affiliate payouts every Monday at 09:00
    'weekly-affiliate-payouts': {
        'task': 'notifications.tasks.process_affiliate_payouts',
        'schedule': crontab(hour=9, minute=0, day_of_week=1),
    },
    # Cleanup expired promo codes daily at 02:00
    'cleanup-promo-codes': {
        'task': 'notifications.tasks.cleanup_expired_promo_codes',
        'schedule': crontab(hour=2, minute=0),
    },
}
