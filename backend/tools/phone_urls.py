"""Print the URLs to paste into Twilio / Exotel / WhatsApp sandbox:  python -m backend.tools.phone_urls"""

from backend.config import settings
from backend.routes.telephony import stream_url

if __name__ == "__main__":
    if not settings.PUBLIC_BASE_URL or not settings.SECRET_KEY:
        raise SystemExit("Set PUBLIC_BASE_URL (your ngrok/server https URL) and SECRET_KEY in .env first.")
    base = settings.PUBLIC_BASE_URL.rstrip("/")
    print("WhatsApp sandbox  'When a message comes in' (POST):", f"{base}/webhooks/twilio-whatsapp")
    print("Twilio number     'A call comes in' webhook (POST):", f"{base}/telephony/twilio/incoming")
    print("Exotel Voicebot applet stream URL:               ", stream_url("exotel"))
    print("(Twilio stream URL, used automatically):          ", stream_url("twilio"))
