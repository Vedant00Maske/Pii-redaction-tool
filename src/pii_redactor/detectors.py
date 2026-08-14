from __future__ import annotations
import hashlib
import re
from dataclasses import dataclass
from typing import Iterable
from .models import Candidate
from .config import RedactionConfig

EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE = re.compile(r"(?<![\w])(?:\+?\d{1,3}[ -]?)?(?:\(?\d{2,5}\)?[ -]?)\d{3,4}[ -]?\d{3,4}(?![\w])")
SSN = re.compile(r"(?<!\d)\d{3}[- ]\d{2}[- ]\d{4}(?!\d)")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
IP = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])")
DOB_DATE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
    r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4}|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{2,4})\b",
    re.I
)
PIN = re.compile(r"(?<!\d)\d{6}(?!\d)")
ZIP = re.compile(r"(?<!\d)\d{5}(?:-\d{4})?(?!\d)")

BIRTH_CUES = re.compile(r"\b(date of birth|dob|born|birth date|birth)\b", re.I)
ADDRESS_CUES = re.compile(
    r"\b(address|residential|mailing|registered office|street|road|"
    r"avenue|lane|nagar|colony|village|district|state|zip|pin code)\b", re.I
)

def _luhn(s: str) -> bool:
    digits = [int(x) for x in re.sub(r"\D", "", s)]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0

def _valid_ip(s: str) -> bool:
    try:
        return len(s.split(".")) == 4 and all(0 <= int(x) <= 255 for x in s.split("."))
    except ValueError:
        return False
    
URL = re.compile(
    r"\b(?:https?://|www\.)"
    r"(?:[A-Za-z0-9-]+\.)+"
    r"[A-Za-z]{2,}"
    r"(?:/[^\s<>()\[\]{}]*)?",
    re.I,
)

sensitive_domains = {
    "kshinternational.com",
    "nuvama.com",
    "icicisecurities.com",
}

class StructuredDetector:
    def __init__(self, config: RedactionConfig):
        self.config = config

    def detect(self, text: str) -> list[Candidate]:
        out = []
        if "EMAIL" in self.config.enabled_types:
            out += [Candidate(m.start(), m.end(), "EMAIL", "regex", 0.99) for m in EMAIL.finditer(text)]
        if "SSN" in self.config.enabled_types:
            out += [Candidate(m.start(), m.end(), "SSN", "regex", 0.99) for m in SSN.finditer(text)]
        if "IP_ADDRESS" in self.config.enabled_types:
            out += [Candidate(m.start(), m.end(), "IP_ADDRESS", "regex", 0.99)
                    for m in IP.finditer(text) if _valid_ip(m.group())]
        if "CREDIT_CARD" in self.config.enabled_types:
            out += [Candidate(m.start(), m.end(), "CREDIT_CARD", "regex+luhn", 0.995)
                    for m in CARD.finditer(text) if _valid_card_candidate(m.group())]
        if "PHONE" in self.config.enabled_types:
            for m in PHONE.finditer(text):
                raw = m.group()
                digits = re.sub(r"\D", "", raw)
                # Reject years, dates, share counts and other numeric prose.
                if 10 <= len(digits) <= 15 and not re.fullmatch(r"(?:19|20)\d{2}[ -]?(?:19|20)?\d{0,4}", raw.strip()):
                    out.append(Candidate(m.start(), m.end(), "PHONE", "regex+digit-count", 0.97))
        return out

def _valid_card_candidate(s):
    digits = re.sub(r"\D", "", s)
    return _luhn(s)

class DateOfBirthDetector:
    def detect(self, text: str) -> list[Candidate]:
        if not BIRTH_CUES.search(text):
            return []
        return [Candidate(m.start(), m.end(), "DOB", "date+birth-context", 0.98)
                for m in DOB_DATE.finditer(text)]

class AddressDetector:
    def detect(self, text: str) -> list[Candidate]:
        if not ADDRESS_CUES.search(text):
            return []
        # Conservative block projection: redact the value after an address cue
        # through the end of the line/cell. ZIP/PIN gives an extra signal.
        out = []
        for m in re.finditer(
            r"\b(?:address|mailing address|residential address|registered office)\s*[:\-]\s*(.+)$",
            text, re.I
        ):
            value = m.group(1).strip()
            if len(value) >= 8:
                start = m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))
                out.append(Candidate(start, m.end(1), "ADDRESS", "address-cue", 0.96))
        return out

class GazetteerDetector:
    def __init__(self, entities: Iterable[tuple[str, str]]):
        self.entities = [(x.lower(), t) for x, t in entities if x.strip()]

    def detect(self, text: str) -> list[Candidate]:
        lower = text.lower()
        out = []
        for value, typ in self.entities:
            if typ not in {"PERSON", "ORG"}:
                continue
            pos = lower.find(value)
            while pos >= 0:
                # hard boundaries prevent matching inside another word
                left_ok = pos == 0 or not text[pos-1].isalnum()
                end = pos + len(value)
                right_ok = end == len(text) or not text[end].isalnum()
                if left_ok and right_ok:
                    out.append(Candidate(pos, end, typ, "gazetteer", 0.94))
                pos = lower.find(value, end)
        return out
