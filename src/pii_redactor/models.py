from dataclasses import dataclass, field
from typing import Optional

PII_TYPES = (
    "PERSON", "EMAIL", "PHONE", "ORG", "ADDRESS",
    "SSN", "CREDIT_CARD", "DOB", "IP_ADDRESS"
)

@dataclass(frozen=True)
class TextRecord:
    record_id: str
    text: str
    xml_path: str
    node_paths: tuple[str, ...] = ()
    table: bool = False

@dataclass(frozen=True)
class Candidate:
    start: int
    end: int
    pii_type: str
    source: str
    score: float = 1.0
    reason: str = ""

@dataclass(frozen=True)
class Redaction:
    start: int
    end: int
    pii_type: str
    replacement: str
    source: str
    score: float
    reason: str = ""

@dataclass
class EvaluationResult:
    per_type: dict = field(default_factory=dict)
    macro_precision: float = 0.0
    macro_recall: float = 0.0
    macro_f1: float = 0.0
    boundary_f1: float = 0.0
    pii_protection_score: float = 0.0
    leakage_rate: float = 0.0
