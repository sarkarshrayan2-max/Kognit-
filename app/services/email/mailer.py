"""Lightweight SMTP email delivery service for password resets and invitations.

Gracefully logs a debug notice and returns False when SMTP_HOST is not configured
(so local development works without requiring an external email server).
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("kognit.email")


def send_email(
    *,
    to_email: str,
    subject: str,
    body_text: str,
) -> bool:
    host = (settings.smtp_host or "").strip()
    if not host:
        logger.info("SMTP_HOST not configured; skipping email to recipient.")
        return False

    msg = EmailMessage()
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    try:
        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(host, settings.smtp_port, timeout=15) as server:
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, settings.smtp_port, timeout=15) as server:
                if settings.smtp_use_tls:
                    server.starttls()
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        return True
    except Exception:
        logger.exception("Failed sending SMTP email.")
        return False


def send_password_reset_email(to_email: str, reset_token: str) -> bool:
    base = (settings.app_public_url or "http://localhost:5500").rstrip("/")
    link = f"{base}/app?reset_token={reset_token}"
    body = (
        "A password reset was requested for your KOGNIT account.\n\n"
        f"Use this link within {settings.password_reset_expire_minutes} minutes:\n"
        f"{link}\n\n"
        "If you did not request this, you can safely ignore this email."
    )
    return send_email(to_email=to_email, subject="KOGNIT Password Reset", body_text=body)


def send_invitation_email(to_email: str, role: str, invitation_token: str) -> bool:
    base = (settings.app_public_url or "http://localhost:5500").rstrip("/")
    link = f"{base}/app?invite={invitation_token}"
    body = (
        f"You have been invited to join KOGNIT with the role: {role}.\n\n"
        f"Complete your registration within {settings.invitation_expire_hours} hours:\n"
        f"{link}\n"
    )
    return send_email(to_email=to_email, subject="Invitation to KOGNIT", body_text=body)
