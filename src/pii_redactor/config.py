from dataclasses import dataclass, field
import argparse
import re

@dataclass
class RedactionConfig:
    allowlist: set[str] = field(default_factory=lambda: {
        "order", "ticket", "invoice", "account", "reference",
        "prospectus", "company", "address", "phone", "email",
        "date", "name", "customer", "client"
    })
    enabled_types: set[str] = field(default_factory=lambda: {
        "PERSON", "EMAIL", "PHONE", "ORG", "ADDRESS",
        "SSN", "CREDIT_CARD", "DOB", "IP_ADDRESS"
    })
    confidence_threshold: float = 0.70
    fake_domain: str = "example.com"
    salt: str = "assignment-demo"

    def validate(self):
        if not 0 <= self.confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1")
        if not re.fullmatch(r"[A-Za-z0-9.-]+", self.fake_domain):
            raise ValueError("fake_domain contains invalid characters")
        return self

def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Context-aware DOCX PII redactor")
    p.add_argument("input", help="Input DOCX")
    p.add_argument("-o", "--output", default="redacted.docx")
    p.add_argument("--report", default="evaluation_report.json")
    p.add_argument("--threshold", type=float, default=0.70)
    p.add_argument("--model", default="en_core_web_sm")
    p.add_argument("--evaluate", help="Optional gold JSON for evaluation")
    p.add_argument("--debug", action="store_true")
    return p.parse_args(argv)
