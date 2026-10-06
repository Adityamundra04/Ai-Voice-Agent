"""
Telephony provider (Week 2). SRS: CALL-1, CALL-2, CALL-6.

Exotel first (TELEPHONY_PROVIDER=exotel), Twilio as alternative.
Responsibilities: answer webhook, bidirectional media stream (8 kHz mu-law),
call transfer to OWNER_PHONE, hang up, SMS send (relay fallback).
"""
