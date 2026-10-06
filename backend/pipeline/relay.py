"""
Live relay state machine (Week 3). SRS: RELAY-1..11.

States:
    SCREENING        agent asks name and purpose
    WAITING_OWNER    caller turn sent to owner; filler line played
    SPEAKING_REPLY   owner's typed reply is spoken to the caller
    TAKING_MESSAGE   no reply within RELAY_TIMEOUT_SECS
    TRANSFERRING     owner sent /transfer, or VIP caller
    ENDED

Owner commands: /transfer  /end  /book <time>  /msg
Only messages from OWNER_WHATSAPP (or TELEGRAM_OWNER_CHAT_ID) are accepted.
"""
