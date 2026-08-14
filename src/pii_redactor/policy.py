from __future__ import annotations
import re
from .models import Candidate
from .config import RedactionConfig
LABEL_CONTEXT = re.compile(r"\b(name|full name|applicant|customer|contact|director|promoter|company|organisation|organization|employer|address)\b", re.I)

GENERIC_SINGLETONS = {
    "offer",
    "offers",
    "risk",
    "risks",
    "issue",
    "issues",
    "system",
    "systems",
    "email",
    "e-mail",
    "telephone",
    "phone",
    "website",
    "address",
    "company",
    "general",
    "information",
    "management",
    "manager",
    "registrar",
    "auditor",
    "promoter",
    "shareholder",
    "shares",
    "equity",
}

def _is_word(text,start,end):
    return (start==0 or not text[start-1].isalnum()) and (end==len(text) or not text[end].isalnum())

def filter_candidates(text,candidates,config):
    out=[]
    for c in candidates:
        if c.pii_type not in config.enabled_types: continue
        value=text[c.start:c.end]
        normalized = re.sub(r"\s+", " ", value.strip().casefold())

        if (
                c.pii_type in {"PERSON", "ORG"}
                and normalized in GENERIC_SINGLETONS
        ):
            continue
        if not value.strip() or not _is_word(text,c.start,c.end): continue
        if value.strip().lower() in config.allowlist: continue
        if c.pii_type in {'PERSON','ORG'}:
            window=text[max(0,c.start-80):min(len(text),c.end+80)]
            if LABEL_CONTEXT.search(window):
                c=Candidate(c.start,c.end,c.pii_type,c.source,min(1.0,c.score+0.05),c.reason+' + context')
            elif c.source == "spacy-ner":

    # spaCy is only a proposal engine.
    # It must have passed the stricter semantic checks in ner.py.
    #
    # Multi-token PERSON/ORG entities can survive here.
    # Single-token entities require contextual support.

                tokens = re.findall(
                    r"[A-Za-z][A-Za-z'’.-]*",
                    value,
                )

                if len(tokens) == 1:
                    continue
            elif c.source not in {'context-label','context-promoter-list','context-org-suffix','document-gazetteer'}:
                continue
        if c.score >= config.confidence_threshold: out.append(c)
    return out

def resolve_spans(candidates):
    ordered=sorted(candidates,key=lambda c:(-c.score,-(c.end-c.start),c.start))
    chosen=[]
    for c in ordered:
        if all(c.end<=x.start or c.start>=x.end for x in chosen): chosen.append(c)
    return sorted(chosen,key=lambda c:c.start)
