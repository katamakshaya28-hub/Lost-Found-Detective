"""Notification interface with in-app delivery and optional SMTP email."""
from email.message import EmailMessage
import smtplib

from app.models.schemas import Notification


class Notifier:
    """Persist in-app messages and email when SMTP is configured."""
    def __init__(self, repo, settings) -> None:
        self.repo, self.settings = repo, settings

    async def send(self, user_id: str, title: str, message: str) -> None:
        """Deliver a notification without logging secrets or message content."""
        await self.repo.add_notification(Notification(user_id=user_id, title=title, message=message))
        if self.settings.smtp_host and self.settings.smtp_from:
            email = EmailMessage()
            email["Subject"], email["From"], email["To"] = title, self.settings.smtp_from, user_id
            email.set_content(message)
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=8) as server:
                server.starttls()
                if self.settings.smtp_user:
                    server.login(self.settings.smtp_user, self.settings.smtp_password)
                server.send_message(email)
