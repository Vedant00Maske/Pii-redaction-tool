from __future__ import annotations

import re
from collections import Counter

from .models import Candidate
from .config import RedactionConfig


# ---------------------------------------------------------------------------
# Generic document vocabulary
# ---------------------------------------------------------------------------
#
# These words frequently occur in prospectuses, legal documents, financial
# documents, addresses, and tables. spaCy can occasionally classify phrases
# containing these words as PERSON/ORG even though they are not PII.
#
# IMPORTANT:
# These are veto words for spaCy proposals only.
# Structured detectors and explicit context detectors are unaffected.
#
GENERIC_NER_WORDS = {
    # Financial / document terminology
    "offer",
    "offers",
    "issue",
    "issues",
    "capital",
    "equity",
    "share",
    "shares",
    "price",
    "prices",
    "floor",
    "cap",
    "value",
    "face",
    "amount",
    "amounts",

    # Investment terminology
    "investor",
    "investors",
    "institutional",
    "institutionals",
    "qualified",
    "non-institutional",
    "anchor",
    "bid",
    "bids",
    "closing",
    "day",
    "days",

    # Legal / document terminology
    "risk",
    "risks",
    "general",
    "information",
    "document",
    "documents",
    "section",
    "chapter",
    "part",
    "page",
    "pages",
    "schedule",
    "terms",
    "conditions",
    "accordance",
    "agreement",
    "agreements",
    "procedure",
    "procedures",
    "regulation",
    "regulations",
    "regulatory",
    "applicable",

    # Corporate terminology
    "company",
    "companies",
    "corporate",
    "corporation",
    "promoter",
    "promoters",
    "shareholder",
    "shareholders",
    "selling",
    "management",
    "manager",
    "managers",
    "director",
    "directors",
    "auditor",
    "auditors",
    "registrar",
    "registrars",
    "secretary",
    "officer",
    "officers",

    # Communication
    "email",
    "e-mail",
    "telephone",
    "phone",
    "website",
    "websites",
    "address",

    # Address / location vocabulary
    "village",
    "taluka",
    "road",
    "street",
    "lane",
    "pune",
    "mumbai",
    "india",
    "maharashtra",

    # Miscellaneous legal / financial English
    "inter",
    "alia",
    "widely",
    "circulated",
    "daily",
    "newspaper",
    "stock",
    "exchange",
    "securities",
}

GENERIC_PERSON_ROLE_WORDS = {
    "bidder",
    "bidders",
    "investor",
    "investors",
    "fund",
    "funds",
    "shareholder",
    "shareholders",
    "intermediary",
    "intermediaries",
    "bank",
    "banks",
    "trust",
    "trusts",
    "promoter",
    "promoters",
    "branch",
    "committee",
    "management",
    "personnel",
    "schedule",
    "rules",
    "standards",
    "agreement",
    "agreements",
    "scheme",
    "circular",
    "circulars",

    # Additional document/location vocabulary
    "facility",
    "slip",
    "acknowledgement",
    "acknowledgment",
    "office",
    "period",
    "portion",
    "price",
    "account",
    "structure",
    "history",
    "capital",
    "equity",
    "shares",
    "stock",
    "exchange",
    "regulation",
    "regulations",
    "act",
    "code",
    "form",
    "forms",
    "section",
    "chapter",
    "schedule",
    "park",
    "industrial",
    "complex",
    "centre",
    "center",
    "road",
    "street",
    "marg",
    "village",
    "taluka",
    "east",
    "west",
    "north",
    "south",
    "corrigenda",
    "corrigendum",
}

GENERIC_ORG_WORDS = {
    # Document / financial concepts
    "offer",
    "issue",
    "period",
    "price",
    "portion",
    "shares",
    "share",
    "equity",
    "capital",
    "structure",
    "history",
    "account",
    "amount",
    "date",
    "day",
    "days",

    # Roles / groups
    "intermediary",
    "intermediaries",
    "bidder",
    "bidders",
    "investor",
    "investors",
    "fund",
    "funds",
    "bank",
    "banks",
    "committee",
    "management",
    "personnel",
    "shareholders",
    "promoter",
    "promoters",
    "group",
    "trust",
    "trusts",

    # Legal/document entities that are not companies
    "rules",
    "regulations",
    "regulation",
    "act",
    "standards",
    "scheme",
    "circular",
    "circulars",
    "agreement",
    "agreements",
    "office",
    "registrar",

    # Generic location/address entities
    "village",
    "taluka",
    "road",
    "street",
    "lane",
    "marg",
    "complex",
    "centre",
    "center",
    "park",
    "industrial",
    "facility",
}

# ---------------------------------------------------------------------------
# Known high-confidence false-positive phrases
# ---------------------------------------------------------------------------
#
# These are not the main mechanism. They are regression guards for phrases
# that a generic NER model is known to misclassify.
#
GENERIC_NER_PHRASES = {
    "issue of capital",
    "qualified institutional buyers",
    "non-institutional investors",
    "anchor investors",
    "bid offer closing day",
    "split of equity shares",
    "the equity shares",
    "equity shares",
    "the floor price",
    "cap price",
    "promoter selling shareholders",
    "the promoter selling shareholders",
    "designated stock exchange",
    "statutory auditors",
    "registrar of companies",
    "equity share capital",
    "equity share capital of our company",
    "face value of the equity",
    "widely circulated marathi daily newspaper",
    "websites in accordance with securities",
    "inter alia",
}


# ---------------------------------------------------------------------------
# Location/address tokens
# ---------------------------------------------------------------------------

LOCATION_WORDS = {
    "village",
    "taluka",
    "road",
    "street",
    "lane",
    "pune",
    "mumbai",
    "maharashtra",
    "india",
}


class SpacyNerDetector:
    """
    spaCy is a semantic proposal layer, not the final redaction authority.

    PERSON/ORG proposals are filtered using:

        1. generic-document vocabulary
        2. known false-positive phrases
        3. document frequency
        4. token count
        5. heading detection
        6. address/location protection
        7. surrounding semantic context
        8. organization-name structure

    Structured PII such as EMAIL, PHONE, SSN, CARD and IP should continue
    to be handled by deterministic detectors.
    """

    def __init__(
        self,
        model_name="en_core_web_sm",
        config=None,
        document_frequency=None,
    ):
        import spacy

        self.config = config or RedactionConfig()

        self.document_frequency = (
            document_frequency
            if document_frequency is not None
            else Counter()
        )

        self.model_loaded = False

        try:
            self.nlp = spacy.load(
                model_name,
                disable=[
                    "parser",
                    "lemmatizer",
                    "textcat",
                ],
            )

            self.model_loaded = True

        except Exception:
            # Fail safely if the spaCy model isn't installed.
            self.nlp = spacy.blank("en")

    # ------------------------------------------------------------------
    # Basic helpers
    # ------------------------------------------------------------------

    def _tokens(self, value):
        return re.findall(
            r"[A-Za-z][A-Za-z'’.-]*",
            value.casefold(),
        )

    def _is_generic(self, value):
        """
        True when every token is generic document vocabulary.
        """

        tokens = self._tokens(value)

        if not tokens:
            return True

        return all(
            token in GENERIC_NER_WORDS
            for token in tokens
        )

    def _is_generic_ner_phrase(self, value):
        """
        Detect phrases that are composed primarily of generic financial,
        legal, document, or address vocabulary.
        """

        normalized = re.sub(
            r"\s+",
            " ",
            value.strip().casefold(),
        )

        if not normalized:
            return True

        # Explicit regression phrases.
        if normalized in GENERIC_NER_PHRASES:
            return True

        tokens = self._tokens(normalized)

        if not tokens:
            return True

        generic_count = sum(
            token in GENERIC_NER_WORDS
            for token in tokens
        )

        generic_ratio = generic_count / len(tokens)

        # If 75% or more of a multi-token entity is generic document
        # vocabulary, it is very likely a false positive.
        if len(tokens) >= 2 and generic_ratio >= 0.75:
            return True

        return False

    def _is_common_single_word(self, value):
        """
        Single-token entities are much less reliable than multi-token names.
        """

        tokens = self._tokens(value)

        if len(tokens) != 1:
            return False

        token = tokens[0]

        return (
            token in GENERIC_NER_WORDS
            or self.document_frequency.get(token, 0) >= 5
        )

    def _looks_like_heading(self, value):
        """
        Avoid short uppercase headings such as:

            OFFER
            RISKS
            SYSTEMS
        """

        words = value.split()

        if not words:
            return True

        if len(words) <= 4 and value.upper() == value:
            return True

        return False

    # ------------------------------------------------------------------
    # Context helpers
    # ------------------------------------------------------------------

    def _has_person_context(self, text, start, end):
        window = text[
            max(0, start - 100):
            min(len(text), end + 100)
        ].casefold()

        cues = (
            "contact person",
            "customer",
            "client",
            "applicant",
            "director",
            "promoter",
            "shareholder",
            "name of",
            "full name",
            "person",
            "employee",
            "secretary",
            "officer",
        )

        return any(
            cue in window
            for cue in cues
        )

    def _has_org_context(self, text, start, end):
        window = text[
            max(0, start - 100):
            min(len(text), end + 100)
        ].casefold()

        cues = (
            "company",
            "limited",
            "ltd",
            "llp",
            "corporation",
            "organization",
            "organisation",
            "registrar",
            "bank",
            "securities",
            "management",
            "inc.",
            "incorporated",
            "subsidiary",
            "promoter",
        )

        return any(
            cue in window
            for cue in cues
        )

            # ------------------------------------------------------------------
            # PERSON filtering
            # ------------------------------------------------------------------

    def _allow_person(self, ent, text):
            value = ent.text.strip()

            if not value:
                return False

            # --------------------------------------------------------------
            # 1. Generic financial/legal/document phrase veto
            # --------------------------------------------------------------
            if self._is_generic_ner_phrase(value):
                return False

            if self._is_generic(value):
                return False

            # --------------------------------------------------------------
            # 2. Heading protection
            # --------------------------------------------------------------
            if self._looks_like_heading(value):
                return False

            tokens = self._tokens(value)

            if not tokens:
                return False

            # --------------------------------------------------------------
            # 3. Reject words that strongly indicate this is NOT a person
            # --------------------------------------------------------------
            if any(
                token in GENERIC_PERSON_ROLE_WORDS
                for token in tokens
            ):
                return False

            # --------------------------------------------------------------
            # 4. Reject address/location fragments
            # --------------------------------------------------------------
            if any(
                token in LOCATION_WORDS
                for token in tokens
            ):
                return False

            # --------------------------------------------------------------
            # 5. A person name normally contains >= 2 tokens
            #
            # Single-token PERSON predictions are accepted only when
            # surrounding context explicitly indicates a person's name.
            # --------------------------------------------------------------
            if len(tokens) < 2:
                return self._has_person_context(
                    text,
                    ent.start_char,
                    ent.end_char,
                )

            # --------------------------------------------------------------
            # 6. Reject obvious document fragments
            # --------------------------------------------------------------
            value_lower = value.casefold()

            document_patterns = (
                "thereof",
                "thereto",
                "therein",
                "hereby",
                "herein",
                "hereof",
                "pursuant",
                "accordance",
            )

            if any(
                pattern in value_lower
                for pattern in document_patterns
            ):
                return False

            return True
    # ------------------------------------------------------------------
    # ORG filtering
    # ------------------------------------------------------------------

    def _allow_org(self, ent, text):
            value = ent.text.strip()
        
            if not value:
                return False
        
            normalized = re.sub(
                r"\s+",
                " ",
                value.casefold(),
            )
        
            # --------------------------------------------------------------
            # 1. Generic document/financial phrase
            # --------------------------------------------------------------
            if self._is_generic_ner_phrase(value):
                return False
        
            if self._is_generic(value):
                return False
        
            # --------------------------------------------------------------
            # 2. Heading protection
            # --------------------------------------------------------------
            if self._looks_like_heading(value):
                return False
        
            tokens = self._tokens(value)
        
            if len(tokens) < 2:
                return False
        
            # --------------------------------------------------------------
            # 3. Reject generic organizational concepts
            #
            # Example:
            #   "Promoter Group"
            #   "Risk Management Committee"
            #   "Designated Intermediaries"
            # --------------------------------------------------------------
            generic_org_count = sum(
                token in GENERIC_ORG_WORDS
                for token in tokens
            )
        
            generic_org_ratio = (
                generic_org_count / len(tokens)
            )
        
            if generic_org_ratio >= 0.5:
                return False
        
            # --------------------------------------------------------------
            # 4. Legal company suffix
            #
            # This is the strongest spaCy ORG signal.
            # --------------------------------------------------------------
            legal_suffixes = (
                "limited",
                "ltd",
                "private limited",
                "pvt ltd",
                "llp",
                "inc",
                "inc.",
                "incorporated",
                "corporation",
            )
        
            has_legal_suffix = any(
                normalized.endswith(suffix)
                for suffix in legal_suffixes
            )
        
            if has_legal_suffix:
                return True
        
            # --------------------------------------------------------------
            # 5. Explicit organization context
            #
            # Context alone is NOT enough anymore.
            # --------------------------------------------------------------
            if not self._has_org_context(
                text,
                ent.start_char,
                ent.end_char,
            ):
                return False
        
            # --------------------------------------------------------------
            # 6. Require at least one distinctive token.
            #
            # Avoid:
            #   "Sponsor Banks"
            #   "Designated Intermediaries"
            #   "Registered Office"
            # --------------------------------------------------------------
            distinctive_tokens = [
                token
                for token in tokens
                if (
                    token not in GENERIC_ORG_WORDS
                    and token not in GENERIC_NER_WORDS
                )
            ]
        
            if not distinctive_tokens:
                return False
        
            return True
    # ------------------------------------------------------------------
    # Main detector
    # ------------------------------------------------------------------

    def detect(self, text):
        if not self.model_loaded:
            return []

        doc = self.nlp(text)

        out = []

        for ent in doc.ents:

            if (
                ent.label_ == "PERSON"
                and "PERSON" in self.config.enabled_types
                and self._allow_person(ent, text)
            ):
                out.append(
                    Candidate(
                        ent.start_char,
                        ent.end_char,
                        "PERSON",
                        "spacy-ner",
                        0.84,
                        "spaCy PERSON proposal passed policy pre-filter",
                    )
                )

            elif (
                ent.label_ == "ORG"
                and "ORG" in self.config.enabled_types
                and self._allow_org(ent, text)
            ):
                out.append(
                    Candidate(
                        ent.start_char,
                        ent.end_char,
                        "ORG",
                        "spacy-ner",
                        0.84,
                        "spaCy ORG proposal passed policy pre-filter",
                    )
                )

        return out