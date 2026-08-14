import hashlib
import re
from .models import Candidate
from .config import RedactionConfig

FIRST = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Avery", "Parker"]
LAST = ["Smith", "Patel", "Miller", "Shah", "Johnson", "Brown", "Davis", "Wilson"]
COMPANIES = ["Acme Holdings", "Northstar Labs", "BlueRiver Systems", "Cedar Industries"]

def _stable_index(value, n, salt):
    h = hashlib.sha256((salt + "|" + value).encode()).digest()
    return int.from_bytes(h[:4], "big") % n


def replacement(text: str, c: Candidate, config: RedactionConfig) -> str:
    value = text[c.start:c.end]
    i = _stable_index(value, len(FIRST), config.salt)
    if c.pii_type == "PERSON":
        return f"{FIRST[i]} {LAST[_stable_index(value, len(LAST), config.salt)]}"
    if c.pii_type == "ORG":
        return COMPANIES[i % len(COMPANIES)]
    if c.pii_type == "EMAIL":
        i = _stable_index(value, len(FIRST), config.salt)
    
        fake_first = FIRST[i].lower()
        fake_last = LAST[
            _stable_index(value, len(LAST), config.salt)
        ].lower()
    
        return f"{fake_first}.{fake_last}@{config.fake_domain}"
    if c.pii_type == "PHONE":
        return "+91 1234567645"
    if c.pii_type == "SSN":
        return "000-00-0000"
    if c.pii_type == "CREDIT_CARD":
        return "4111 1111 1111 1111"
    if c.pii_type == "DOB":
        return "01/01/1990"
    if c.pii_type == "IP_ADDRESS":
        return "192.0.2.1"
    if c.pii_type == "ADDRESS":
        return "123 Example Street, Bengaluru, Karnataka 560001"
    if c.pii_type == "URL":
        return "https://company.example.com"
    return "[REDACTED]"
