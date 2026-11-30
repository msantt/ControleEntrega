"""Envio de email. Dois modos (EMAIL_MODE):
  console -> não envia; registra no log e guarda em `outbox` (dev e testes)
  smtp    -> envia de verdade pelo servidor SMTP configurado
Quem chama não precisa saber qual está ativo."""
import logging
import smtplib
from collections import deque
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("controle_entrega.email")
outbox: deque[dict] = deque(maxlen=50)  # últimos emails "enviados" no modo console


class EmailError(Exception):
    pass


def send_email(to: str, subject: str, body: str) -> None:
    s = get_settings()
    if s.EMAIL_MODE == "console":
        outbox.append({"to": to, "subject": subject, "body": body})
        logger.info("[EMAIL console] para=%s assunto=%s\n%s", to, subject, body)
        return

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.SMTP_FROM, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=10) as smtp:
            if s.SMTP_STARTTLS:
                smtp.starttls()
            if s.SMTP_USER:
                smtp.login(s.SMTP_USER, s.SMTP_PASSWORD or "")
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as e:  # rede, autenticação, recusa do servidor...
        logger.error("Falha ao enviar email para %s: %s", to, e)
        raise EmailError(f"Não foi possível enviar o email ({e.__class__.__name__})") from e
