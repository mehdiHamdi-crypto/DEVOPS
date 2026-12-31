"""Envoi d'e-mails par SMTP (Mailpit en développement)."""
import os
import smtplib
from email.message import EmailMessage


def envoyer_email(destinataire, sujet, corps):
    """Renvoie False sans rien envoyer si SMTP_HOST n'est pas défini."""
    hote = os.getenv("SMTP_HOST")
    if not hote:
        return False
    message = EmailMessage()
    message["From"] = os.getenv("SMTP_FROM", "taskflow@localhost")
    message["To"] = destinataire
    message["Subject"] = sujet
    message.set_content(corps)
    with smtplib.SMTP(hote, int(os.getenv("SMTP_PORT", "1025")), timeout=10) as smtp:
        smtp.send_message(message)
    return True
