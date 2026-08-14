from __future__ import annotations
from .models import Candidate

import re

from .models import Candidate


CAP = r"[A-Z][A-Za-z'’.-]+"
NAME = rf"{CAP}(?:\s+{CAP}){{1,3}}"


PERSON_FIELD = re.compile(
    r"""
    \b(?:
        contact\s+person
        |customer
        |client
        |applicant
        |full\s+name
        |name\s+of\s+(?:the\s+)?
            (?:promoter|director|shareholder|applicant)
        |(?:promoter|director|shareholder)\s+name
    )
    \s*[:\-]\s*
    (?P<value>[^\n;|]+)
    """,
    re.I | re.X,
)


PROMOTER_LINE = re.compile(
    r"\b(?:our promoters?|promoter selling shareholders?)\s*:\s*(?P<names>[^\n]+)",
    re.I,
)


ORG_SUFFIX = re.compile(
    rf"""
    \b
    (?P<org>
        {NAME}
        \s+
        (?:
            Limited
            |Ltd\.?
            |Private Limited
            |Pvt\.?\s+Ltd\.?
            |LLP
            |Foundation
            |Family Trust
            |Bank
            |Corporation
            |Industries
            |Securities
            |Finance
            |Management
        )
    )
    \b
    """,
    re.I | re.X,
)


BAD_FIRST = {
    "of",
    "the",
    "and",
    "in",
    "on",
    "for",
    "to",
    "our",
    "by",
    "from",
    "under",
}


GENERIC = {
    "company",
    "companies",
    "secretary",
    "compliance",
    "officer",
    "promoter",
    "promoters",
    "shareholder",
    "shareholders",
    "selling",
    "details",
    "offer",
    "sale",
    "family",
    "trust",
    "account",
    "public",
    "payment",
    "collection",
    "escrow",
    "equity",
    "shares",
    "issue",
    "issues",
    "risk",
    "risks",
}

class ContextEntityDetector:
    def detect(self,text):
        out=[]
        # Contact/name fields: split slash-separated contacts and trim role words.
        for m in PERSON_FIELD.finditer(text):
            value=m.group('value')
            for part in re.split(r'/|,',value):
                part=part.strip()
                toks=part.split()
                while toks and toks[-1].lower().strip('.,') in GENERIC: toks.pop()
                if 2<=len(toks)<=3 and all(re.fullmatch(CAP,t) for t in toks):
                    name=' '.join(toks)
                    pos=text.find(name,m.start('value'),m.end('value'))
                    if pos>=0: out.append(Candidate(pos,pos+len(name),'PERSON','context-label',0.96,'explicit person field'))
        for m in PROMOTER_LINE.finditer(text):
            names=m.group('names'); base=m.start('names')
            for part in re.split(r',|\band\b',names,flags=re.I):
                part=part.strip(' ;:-')
                if re.search(r'\b(?:Trust|Limited|LLP|Private)\b',part,re.I): continue
                nm=re.fullmatch(NAME,part)
                if nm and self._valid_person(part):
                    start=text.find(part,base,base+len(names)+1)
                    if start>=0: out.append(Candidate(start,start+len(part),'PERSON','context-promoter-list',0.95,'promoter list'))
        for m in ORG_SUFFIX.finditer(text):
            value = m.group("org").strip()
            first = value.split()[0].lower()

            if first in BAD_FIRST:
                continue

            if not self._valid_org(value):
                continue

            out.append(
                Candidate(
                    m.start("org"),
                    m.end("org"),
                    "ORG",
                    "context-org-suffix",
                    0.92,
                    "legal organization suffix with distinctive token",
                )
            )
        return out

    def _valid_person(self,value):
        words=value.split()
        return 2<=len(words)<=4 and not any(w.lower().strip('.') in GENERIC for w in words)
    
    def _valid_org(self, value):
        words = re.findall(r"[A-Za-z]+", value.casefold())

        if len(words) < 2 or len(words) > 7:
            return False

    # Generic financial/legal/document vocabulary.
        generic_words = {
            "public",
            "private",
            "offer",
            "offers",
            "account",
            "accounts",
            "bank",
            "banks",
            "escrow",
            "collection",
            "collections",
            "payment",
            "payments",
            "issue",
            "issues",
            "share",
            "shares",
            "equity",
            "risk",
            "risks",
            "general",
            "company",
            "companies",
            "promoter",
            "promoters",
            "shareholder",
            "shareholders",
            "selling",
            "management",
            "manager",
            "registrar",
            "auditor",
            "telephone",
            "phone",
            "email",
            "e-mail",
            "website",
            "address",
            "system",
            "systems",
        }

    # If EVERY word is generic document vocabulary,
    # this is definitely not a useful organization name.
    #
    # Examples:
    #
    # Public Offer Account Bank
    # Offer Escrow Collection Bank
    # General Risk Management
    #
        if all(word in generic_words for word in words):
            return False

    # Remove generic words and see whether anything distinctive
    # remains.
        distinctive = [
            word
            for word in words
            if word not in generic_words
        ]

        if not distinctive:
            return False

        return True

class DocumentGazetteer:

    GENERIC_SEEDS = {
        "offer",
        "offers",
        "risk",
        "risks",
        "issue",
        "issues",
        "system",
        "systems",
        "company",
        "companies",
        "email",
        "e-mail",
        "telephone",
        "phone",
        "website",
        "address",
        "share",
        "shares",
        "equity",
        "promoter",
        "promoters",
        "shareholder",
        "shareholders",
        "manager",
        "management",
        "registrar",
        "auditor",
        "bank",
        "banks",
        "account",
        "accounts",
    }

    def __init__(self, seeds):
        self.seeds = []

        seen = set()

        for value, pii_type in seeds:

            value = value.strip()

            if not value:
                continue

            normalized = value.casefold()

            # Never put generic document vocabulary into
            # the document-local gazetteer.
            if normalized in self.GENERIC_SEEDS:
                continue

            if len(value) < 4:
                continue

            # Only semantic entities belong here.
            if pii_type not in {"PERSON", "ORG"}:
                continue

            key = (normalized, pii_type)

            if key in seen:
                continue

            seen.add(key)

            self.seeds.append(
                (value, pii_type)
            )

    def detect(self, text):
        """
        Find previously validated PERSON/ORG entities
        in the current text record.

        Matching is case-insensitive but uses hard
        word boundaries so that:

            "Ravi"

        does not match:

            "Ravindra"
        """

        lower_text = text.casefold()

        candidates = []

        for value, pii_type in self.seeds:

            needle = value.casefold()

            start = 0

            while True:

                position = lower_text.find(
                    needle,
                    start,
                )

                if position == -1:
                    break

                end = position + len(value)

                # Hard left boundary.
                left_ok = (
                    position == 0
                    or not text[position - 1].isalnum()
                )

                # Hard right boundary.
                right_ok = (
                    end == len(text)
                    or not text[end].isalnum()
                )

                if left_ok and right_ok:

                    candidates.append(
                        Candidate(
                            position,
                            end,
                            pii_type,
                            "document-gazetteer",
                            0.94,
                            "validated document-local entity",
                        )
                    )

                start = end

        return candidates