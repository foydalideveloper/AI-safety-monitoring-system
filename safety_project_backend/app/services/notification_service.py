# safety_project_backend/app/services/notification_service.py - THE FINAL, UPGRADED VERSION

import logging
import smtplib
import requests
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from app.config import settings
from typing import Optional

class NotificationService:
    def __init__(self):
        # Telegram setup
        if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID:
            self.telegram_configured = True
            self.telegram_api_url_message = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
            self.telegram_api_url_photo = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendPhoto"
        else:
            self.telegram_configured = False
            logging.warning("Telegram not configured in settings. Alerts will not be sent.")
        
        logging.info("NotificationService initialized.")

    def send_alert_with_image(self, alert_message: str, image_path: str):
        """Dispatches alerts with an image to all configured channels."""
        logging.info(f"Dispatching alert with image '{image_path}': {alert_message}")
        
        image_path_obj = Path(image_path)
        if not image_path_obj.is_file():
            logging.error(f"Snapshot image not found at path: {image_path}. Sending text-only alert.")
            self.send_alert_text_only(alert_message)
            return

        self._send_email_with_image(alert_message, image_path_obj)
        self._send_telegram_with_image(alert_message, image_path_obj)

    def send_alert_text_only(self, alert_message: str):
        """Fallback method to send text-only alerts if image is missing."""
        logging.warning("Sending text-only alert.")
        # This re-uses the logic from the simple text-only functions
        self._send_email_with_image(alert_message, None)
        self._send_telegram_with_image(alert_message, None)

    def _send_email_with_image(self, message: str, image_path: Optional[Path]):
        if not all([settings.SMTP_SERVER, settings.SMTP_PORT, settings.SMTP_SENDER_EMAIL, settings.SMTP_SENDER_PASSWORD, settings.EMAIL_RECEIVER]):
            logging.warning("SMTP not fully configured. Skipping email alert.")
            return
        
        # Create a multipart message
        msg = MIMEMultipart()
        msg['Subject'] = '⚠️ AI Safety Alert Triggered!'
        msg['From'] = settings.SMTP_SENDER_EMAIL
        msg['To'] = settings.EMAIL_RECEIVER
        
        # Attach the text part
        msg.attach(MIMEText(message, 'plain'))

        # Attach the image part if it exists
        if image_path:
            try:
                with open(image_path, 'rb') as f:
                    img_data = f.read()
                image = MIMEImage(img_data, name=image_path.name)
                msg.attach(image)
            except Exception as e:
                logging.error(f"Could not attach image to email: {e}")

        try:
            with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.SMTP_SENDER_EMAIL, settings.SMTP_SENDER_PASSWORD)
                server.send_message(msg)
            logging.info(f"✅ SMTP email sent successfully to {settings.EMAIL_RECEIVER}.")
        except Exception as e:
            logging.error(f"❌ SMTP Error: {e}")

    def _send_telegram_with_image(self, message: str, image_path: Optional[Path]):
        if not self.telegram_configured:
            logging.warning("Telegram not configured. Skipping Telegram alert.")
            return

        # If an image path is provided and valid, send it as a photo with a caption.
        if image_path and image_path.is_file():
            payload = {'chat_id': settings.TELEGRAM_CHAT_ID, 'caption': message}
            try:
                with open(image_path, 'rb') as f:
                    files = {'photo': f}
                    response = requests.post(self.telegram_api_url_photo, data=payload, files=files, timeout=15)
                response.raise_for_status()
                logging.info("✅ Telegram photo alert sent successfully.")
            except requests.exceptions.RequestException as e:
                logging.error(f"❌ Telegram photo send error: {e}")
        # Otherwise, fall back to sending a text-only message.
        else:
            payload = {'chat_id': settings.TELEGRAM_CHAT_ID, 'text': message}
            try:
                response = requests.post(self.telegram_api_url_message, json=payload, timeout=10)
                response.raise_for_status()
                logging.info("✅ Telegram text-only alert sent successfully.")
            except requests.exceptions.RequestException as e:
                logging.error(f"❌ Telegram text send error: {e}")