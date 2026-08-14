from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .models import Candidate


# ---------------------------------------------------------------------------
# ADDRESS CUES
# ---------------------------------------------------------------------------

# Explicit address labels / contextual phrases.
#
# Supports both:
#
#   Registered Office:
#   Registered Office at
#   having its Registered Office at
#   registered office located at
#   Corporate Office:
#   corporate office at
#   manufacturing facility located at
#
ADDRESS_CONTEXT_RE = re.compile(
    r"""
    \b
    (?:
        registered\s+office
        |
        corporate\s+office
        |
        mailing\s+address
        |
        correspondence\s+address
        |
        residential\s+address
        |
        permanent\s+address
        |
        office\s+address
        |
        manufacturing\s+facility
        |
        factory\s+address
        |
        plant\s+address
        |
        warehouse\s+address
        |
        unit\s+address
    )
    \b
    (?:
        \s*
        (?:
            :|
            at\b|
            located\s+at\b|
            situated\s+at\b
        )
    )?
    """,
    re.I | re.X,
)


# Explicit stop words.
#
# These prevent an address from consuming the next contact field.
ADDRESS_STOP_RE = re.compile(
    r"""
    \b(
        telephone|
        tel\.?|
        phone|
        mobile|
        email|
        e-mail|
        website|
        web|
        contact\s+person|
        contact|
        sebi\s+registration|
        investor\s+grievance
    )\b
    """,
    re.I | re.X,
)


# Stop before a second semantic field in the same sentence.
#
# Example:
#
#   ... Pune, Maharashtra, India and its Corporate Office at 201...
#
# The first address must stop before:
#
#   and its Corporate Office
#
ADDRESS_NEXT_FIELD_RE = re.compile(
    r"""
    \b
    (?:
        and\s+its\s+
        |
        and\s+the\s+
        |
        and\s+our\s+
        |
        and\s+having\s+
    )
    (?:
        registered\s+office|
        corporate\s+office|
        mailing\s+address|
        correspondence\s+address|
        residential\s+address|
        permanent\s+address|
        manufacturing\s+facility|
        factory|
        plant|
        warehouse
    )
    \b
    """,
    re.I | re.X,
)


# Indian PIN.
PIN_RE = re.compile(r"\b\d{3}\s?\d{3}\b")

# General ZIP.
ZIP_RE = re.compile(r"\b\d{5}(?:-\d{4})?\b")

# Address-number evidence.
STREET_NUMBER_RE = re.compile(
    r"""
    (?:
        \b\d{1,5}\s*[/\-]\s*\d{1,5}\b
        |
        \b(?:plot|flat|unit|gat|survey|house|house\s*no\.?|no\.?)
        \s*[-:]?\s*[A-Za-z0-9][A-Za-z0-9/.-]*
    )
    """,
    re.I | re.X,
)


ADDRESS_WORD_RE = re.compile(
    r"""
    \b(
        road|
        rd|
        street|
        st|
        lane|
        ln|
        avenue|
        ave|
        boulevard|
        blvd|
        highway|
        hwy|
        floor|
        fl|
        tower|
        building|
        block|
        plot|
        gat|
        survey|
        taluka|
        tehsil|
        district|
        village|
        nagar|
        colony|
        society|
        apartment|
        apartments|
        complex|
        business\s+centre|
        business\s+center|
        industrial|
        estate|
        park
    )\b
    """,
    re.I | re.X,
)


GENERIC_ADDRESS_WORDS = {
    "the",
    "our",
    "company",
    "companies",
    "located",
    "location",
    "having",
    "at",
    "and",
    "or",
    "of",
    "in",
    "on",
    "near",
    "india",
    "indian",
    "maharashtra",
    "pune",
    "mumbai",
    "delhi",
    "bengaluru",
    "bangalore",
    "road",
    "street",
    "lane",
    "address",
    "office",
    "registered",
    "corporate",
    "mailing",
    "correspondence",
    "residential",
    "permanent",
    "facility",
    "manufacturing",
    "situated",
}


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def normalize_address(value: str) -> str:
    value = value.casefold()

    value = value.replace("–", "-")
    value = value.replace("—", "-")
    value = value.replace("−", "-")

    value = re.sub(r"[,;:/()]", " ", value)
    value = re.sub(r"\s*-\s*", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def address_tokens(value: str) -> set[str]:
    return set(
        re.findall(
            r"[a-z0-9]+",
            normalize_address(value),
        )
    )


def distinctive_tokens(value: str) -> set[str]:
    tokens = address_tokens(value)

    return {
        token
        for token in tokens
        if token not in GENERIC_ADDRESS_WORDS
    }


def has_pin_or_zip(value: str) -> bool:
    return bool(
        PIN_RE.search(value)
        or ZIP_RE.search(value)
    )


def has_street_number(value: str) -> bool:
    return bool(
        STREET_NUMBER_RE.search(value)
    )


def has_address_word(value: str) -> bool:
    return bool(
        ADDRESS_WORD_RE.search(value)
    )


def has_nearby_address_evidence(
    text: str,
    start: int,
    window_size: int = 180,
) -> bool:
    """Require real address evidence shortly after a context cue."""
    window = text[start:start + window_size]
    return (
        has_pin_or_zip(window)
        or has_street_number(window)
        or has_address_word(window)
    )


def is_likely_organization_phrase(value: str) -> bool:
    normalized = normalize_address(value)

    organization_patterns = (
        r"\bregistrar\s+of\s+companies\b",
        r"\bsecurities\s+and\s+exchange\b",
        r"\bstock\s+exchange\b",
        r"\bexchange\s+limited\b",
        r"\bcompanies\s+act\b",
        r"\bsecurities\s+contracts\b",
    )

    return any(
        re.search(pattern, normalized, re.I)
        for pattern in organization_patterns
    )


def trim_address_end(
    text: str,
    start: int,
    end: int,
) -> int:
    """
    Prevent an address from swallowing the next field.
    """

    value = text[start:end]

    stops = []

    match = ADDRESS_STOP_RE.search(value)
    if match:
        stops.append(match.start())

    match = ADDRESS_NEXT_FIELD_RE.search(value)
    if match:
        stops.append(match.start())

    if not stops:
        return end

    return start + min(stops)


# ---------------------------------------------------------------------------
# ADDRESS SEED
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AddressSeed:
    signature: frozenset[str]
    original: str


# ---------------------------------------------------------------------------
# DETECTOR
# ---------------------------------------------------------------------------

class AddressDetector:

    def __init__(
        self,
        min_seed_score: float = 0.90,
        min_overlap: int = 4,
        min_coverage: float = 0.55,
    ):
        self.min_seed_score = min_seed_score
        self.min_overlap = min_overlap
        self.min_coverage = min_coverage

        self.seeds: list[AddressSeed] = []

    # ------------------------------------------------------------------
    # Explicit address scoring
    # ------------------------------------------------------------------

    def _explicit_score(self, text: str) -> float:

        score = 0.0

        if ADDRESS_CONTEXT_RE.search(text):
            score += 0.55

        if has_pin_or_zip(text):
            score += 0.30

        if has_street_number(text):
            score += 0.15

        if has_address_word(text):
            score += 0.15

        if is_likely_organization_phrase(text):
            score -= 0.65

        return max(
            0.0,
            min(0.99, score),
        )

    # ------------------------------------------------------------------
    # Explicit address detection
    # ------------------------------------------------------------------

    def detect_explicit(
        self,
        text: str,
    ) -> list[Candidate]:
    
        if not text.strip():
            return []

        # Phone-only records are handled by PHONE detection, never ADDRESS.
        if re.fullmatch(
            r"\s*(?:telephone|tel\.?|phone|mobile)\s*:?\s*[+\d()\-\s]+",
            text,
            re.I,
        ):
            return []

        candidates = []

        # --------------------------------------------------------------
        # 1. Context-labelled / context-described addresses
        # --------------------------------------------------------------
    
        matches = list(
            ADDRESS_CONTEXT_RE.finditer(text)
        )
    

        for i, match in enumerate(matches):

            # Start immediately after the contextual phrase.
            start = match.end()

            # Skip a colon or whitespace.
            while (
                start < len(text)
                and text[start] in " :-"
            ):
                start += 1

            # Context alone is not sufficient; require nearby address evidence.
            if not has_nearby_address_evidence(text, start):
                continue

            # Determine where this address ends.
            end = len(text)

            # If another address context follows, stop before it.
            if i + 1 < len(matches):
                next_start = matches[i + 1].start()
                end = next_start

                # The next contextual label may be preceded by a connector:
                # "... Maharashtra, India and its Corporate Office at ..."
                # Stop before "and its", not after it.
                connector = re.search(
                    r"\b(?:and\s+(?:its|the|our|having)\s+)$",
                    text[start:end],
                    re.I,
                )
                if connector:
                    end = start + connector.start()

            end = trim_address_end(
                text,
                start,
                end,
            )

            value = text[start:end].strip()

            if not value:
                continue

            # Require actual address evidence.
            #
            # This prevents:
            #
            # "Registered Office of the company..."
            #
            # from becoming an address merely because the phrase exists.
            evidence = (
                has_pin_or_zip(value)
                or has_street_number(value)
                or has_address_word(value)
            )

            if not evidence:
                continue

            # Recover exact non-whitespace span.
            actual_start = start

            while (
                actual_start < end
                and text[actual_start].isspace()
            ):
                actual_start += 1

            actual_end = end

            while (
                actual_end > actual_start
                and text[actual_end - 1].isspace()
            ):
                actual_end -= 1

            candidates.append(
                Candidate(
                    actual_start,
                    actual_end,
                    "ADDRESS",
                    "address-context",
                    0.99,
                    "address identified from contextual phrase",
                )
            )

        if candidates:
            return candidates

        # --------------------------------------------------------------
        # 2. Standalone structured address
        # --------------------------------------------------------------

        score = self._explicit_score(text)

        if (
            has_pin_or_zip(text)
            and (
                has_address_word(text)
                or has_street_number(text)
            )
        ):
            end = trim_address_end(text, 0, len(text))
            if end > 0:
                return [
                    Candidate(
                        0,
                        end,
                        "ADDRESS",
                        "address-structure",
                        0.70,
                        "PIN/ZIP with address structure",
                    )
                ]

        # Strong address even without PIN.
        if (
            score >= 0.90
            and (
                has_address_word(text)
                or has_street_number(text)
            )
        ):
            end = trim_address_end(text, 0, len(text))
            if end > 0:
                return [
                    Candidate(
                        0,
                        end,
                        "ADDRESS",
                        "address-structure",
                        score,
                        "explicit address structure",
                    )
                ]

        return []

    # ------------------------------------------------------------------
    # Learn document-local address seeds
    # ------------------------------------------------------------------

    def learn(
        self,
        records: Iterable,
    ) -> None:

        self.seeds.clear()

        for record in records:

            candidates = self.detect_explicit(
                record.text
            )

            for candidate in candidates:

                if candidate.score < self.min_seed_score:
                    continue

                value = record.text[
                    candidate.start:candidate.end
                ]

                signature = distinctive_tokens(
                    value
                )

                if len(signature) < self.min_overlap:
                    continue

                self.seeds.append(
                    AddressSeed(
                        frozenset(signature),
                        value,
                    )
                )

    # ------------------------------------------------------------------
    # Repeated address matching
    # ------------------------------------------------------------------

    def _best_seed_match(
        self,
        text: str,
    ):
        tokens = distinctive_tokens(text)

        if not tokens:
            return None, 0.0, 0

        best_seed = None
        best_coverage = 0.0
        best_overlap = 0

        for seed in self.seeds:

            overlap = len(
                tokens & set(seed.signature)
            )

            coverage = (
                overlap
                / max(1, len(seed.signature))
            )

            if (
                overlap > best_overlap
                or (
                    overlap == best_overlap
                    and coverage > best_coverage
                )
            ):
                best_seed = seed
                best_overlap = overlap
                best_coverage = coverage

        return (
            best_seed,
            best_coverage,
            best_overlap,
        )

    def detect_repeated(
        self,
        text: str,
    ) -> list[Candidate]:

        if not self.seeds:
            return []

        if is_likely_organization_phrase(text):
            return []

        seed, coverage, overlap = (
            self._best_seed_match(text)
        )

        if seed is None:
            return []

        if overlap < self.min_overlap:
            return []

        if coverage < self.min_coverage:
            return []

        tokens = distinctive_tokens(text)

        if len(tokens) < self.min_overlap:
            return []

        if not (
            has_pin_or_zip(text)
            or has_street_number(text)
            or has_address_word(text)
        ):
            return []

        score = min(
            0.94,
            0.78
            + (
                0.10
                if has_street_number(text)
                else 0.0
            )
            + (
                0.06
                if has_pin_or_zip(text)
                else 0.0
            ),
        )

        end = trim_address_end(text, 0, len(text))
        if end <= 0:
            return []

        return [
            Candidate(
                0,
                end,
                "ADDRESS",
                "address-gazetteer",
                score,
                (
                    "repeated address matched against "
                    "document-local address seed "
                    f"(overlap={overlap}, "
                    f"coverage={coverage:.2f})"
                ),
            )
        ]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def detect(
        self,
        text: str,
    ) -> list[Candidate]:

        explicit = self.detect_explicit(text)

        if explicit:
            return explicit

        return self.detect_repeated(text)