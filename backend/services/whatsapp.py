"""
WhatsApp relay channel (Week 3). SRS: RELAY-1..5, SEC-2, SEC-6.

Meta Cloud API: send messages with WHATSAPP_ACCESS_TOKEN / WHATSAPP_PHONE_NUMBER_ID.
Webhook: verify with WHATSAPP_VERIFY_TOKEN, check X-Hub-Signature-256 with
WHATSAPP_APP_SECRET, accept replies only from OWNER_WHATSAPP.
Replies inside the 24-hour customer-service window are free.
"""
