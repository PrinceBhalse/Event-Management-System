from celery import shared_task
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.conf import settings

User = get_user_model()

@shared_task(bind=True)
def send_event_notification(self, event_id, subject, message, recipient_ids=None):
    """
    Send email notifications to recipient_ids. If recipient_ids is None, no-op.
    Uses Django's send_mail (console backend in settings for dev).
    """
    if not recipient_ids:
        return {'status': 'no_recipients'}

    recipients = list(User.objects.filter(id__in=recipient_ids).values_list('email', flat=True))
    recipients = [r for r in recipients if r]
    if not recipients:
        return {'status': 'no_emails'}

    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        recipients,
        fail_silently=False,
    )
    return {'sent_to': len(recipients)}
