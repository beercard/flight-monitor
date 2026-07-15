"""Notificaciones por Telegram y email (SMTP)."""

from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx
from loguru import logger

from app.core.config import Settings, get_settings
from app.core.exceptions import NotificationError


class NotificationService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------
    # API publica
    # ------------------------------------------------------------------
    def send_alert(self, message: str) -> bool:
        """Alerta inmediata por todos los canales configurados.

        Devuelve True si al menos un canal la entrego.
        """
        subject = "✈️ Flight Monitor - Alerta de precio"
        return self._broadcast(subject, message)

    def send_daily_report(self, report_markdown: str) -> bool:
        subject = "✈️ Flight Monitor - Informe diario"
        return self._broadcast(subject, report_markdown)

    # ------------------------------------------------------------------
    # Canales
    # ------------------------------------------------------------------
    def _broadcast(self, subject: str, body: str) -> bool:
        delivered = False
        if self.settings.telegram_enabled:
            try:
                self._send_telegram(f"*{subject}*\n\n{body}")
                delivered = True
            except NotificationError as exc:
                logger.error("Telegram fallo: {}", exc)
        if self.settings.email_enabled:
            try:
                self._send_email(subject, body)
                delivered = True
            except NotificationError as exc:
                logger.error("Email fallo: {}", exc)
        if not self.settings.telegram_enabled and not self.settings.email_enabled:
            logger.warning("No hay canales de notificacion configurados")
        return delivered

    def _send_telegram(self, text: str) -> None:
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        # Telegram limita los mensajes a 4096 caracteres.
        chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)] or [text]
        try:
            with httpx.Client(timeout=15.0) as client:
                for chunk in chunks:
                    response = client.post(
                        url,
                        json={
                            "chat_id": self.settings.telegram_chat_id,
                            "text": chunk,
                            "parse_mode": "Markdown",
                            "disable_web_page_preview": True,
                        },
                    )
                    if response.status_code != 200:
                        # Reintento sin Markdown (formato invalido es el fallo mas comun).
                        response = client.post(
                            url,
                            json={"chat_id": self.settings.telegram_chat_id, "text": chunk},
                        )
                    response.raise_for_status()
        except httpx.HTTPError as exc:
            raise NotificationError(f"Telegram: {exc}") from exc
        logger.info("Notificacion enviada por Telegram")

    def _send_email(self, subject: str, body: str) -> None:
        s = self.settings
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = s.smtp_from
        msg["To"] = s.smtp_to
        msg.attach(MIMEText(body, "plain", "utf-8"))
        html = "<html><body><pre style='font-family:monospace'>" + (
            body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        ) + "</pre></body></html>"
        msg.attach(MIMEText(html, "html", "utf-8"))

        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as server:
                if s.smtp_use_tls:
                    server.starttls()
                if s.smtp_user and s.smtp_password:
                    server.login(s.smtp_user, s.smtp_password)
                recipients = [r.strip() for r in s.smtp_to.split(",") if r.strip()]
                server.sendmail(s.smtp_from, recipients, msg.as_string())
        except (smtplib.SMTPException, OSError) as exc:
            raise NotificationError(f"SMTP: {exc}") from exc
        logger.info("Notificacion enviada por email a {}", s.smtp_to)
