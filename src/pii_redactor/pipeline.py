from __future__ import annotations

import re
from collections import Counter

from .config import RedactionConfig
from .docx_package import DocxPackage
from .detectors import StructuredDetector, DateOfBirthDetector
from .address import AddressDetector
from .ner import SpacyNerDetector
from .context import ContextEntityDetector, DocumentGazetteer
from .policy import filter_candidates, resolve_spans
from .replacements import replacement
from .models import Candidate


class RedactionPipeline:
    """
    Main document redaction pipeline.

    Processing flow:

        DOCX
          |
          v
        TextRecords
          |
          +--> Structured PII
          |
          +--> Date of Birth
          |
          +--> AddressDetector
          |       |
          |       +--> explicit address detection
          |       +--> document-local address matching
          |
          +--> ContextEntityDetector
          |
          +--> DocumentGazetteer
          |
          +--> spaCy NER
          |
          v
        Policy filtering
          |
          v
        Span resolution
          |
          v
        Replacement generation
          |
          v
        DOCX
    """

    def __init__(
        self,
        config: RedactionConfig,
        model_name: str = "en_core_web_sm",
        debug: bool = False,
    ):
        self.config = config.validate()

        self.structured = StructuredDetector(self.config)
        self.dob = DateOfBirthDetector()

        # New document-aware address detector.
        self.address = AddressDetector()

        self.context = ContextEntityDetector()

        self.model_name = model_name
        self.ner = None

        self.debug = debug

    # ------------------------------------------------------------------
    # Main redaction pipeline
    # ------------------------------------------------------------------

    def redact(
        self,
        input_path,
        output_path,
    ):
        """
        Redact a DOCX document and return the decision report.
        """

        # --------------------------------------------------------------
        # 1. Open DOCX and create text records
        # --------------------------------------------------------------

        pkg = DocxPackage(input_path).open()
        records = pkg.records()

        # --------------------------------------------------------------
        # 2. Build document-wide statistics
        # --------------------------------------------------------------

        document_frequency = self._document_frequency(records)

        # --------------------------------------------------------------
        # 3. Initialize spaCy proposal layer
        # --------------------------------------------------------------

        self.ner = SpacyNerDetector(
            self.model_name,
            self.config,
            document_frequency=document_frequency,
        )

        # --------------------------------------------------------------
        # 4. Learn strong addresses from the complete document
        #
        # This MUST happen before processing individual records.
        #
        # Example:
        #
        #   Registered Office:
        #   11/3, 11/4 and 11/5, Village Birdewadi...
        #
        # becomes an address seed.
        #
        # Later:
        #
        #   11/3, 11/4 and 11/5 Village Birdewadi...
        #
        # can be recognized even without "Registered Office".
        # --------------------------------------------------------------

        self.address.learn(records)

        # --------------------------------------------------------------
        # 5. Build document entity gazetteer
        # --------------------------------------------------------------

        gazetteer = self._build_gazetteer(records)

        # --------------------------------------------------------------
        # 6. Process every text record
        # --------------------------------------------------------------

        decisions = []

        for record in records:

            candidates = []

            # ----------------------------------------------------------
            # Structured PII
            # ----------------------------------------------------------

            candidates.extend(
                self.structured.detect(record.text)
            )

            # ----------------------------------------------------------
            # Date of birth
            # ----------------------------------------------------------

            candidates.extend(
                self.dob.detect(record.text)
            )

            # ----------------------------------------------------------
            # Address
            #
            # Prefer explicit detection.
            #
            # Only if there is no explicit address candidate do we use
            # the document-local address gazetteer.
            # ----------------------------------------------------------

            explicit_addresses = (
                self.address.detect_explicit(record.text)
            )

            if explicit_addresses:
                candidates.extend(explicit_addresses)

            else:
                candidates.extend(
                    self.address.detect_repeated(record.text)
                )

            # ----------------------------------------------------------
            # Contextual PERSON / ORG detection
            # ----------------------------------------------------------

            candidates.extend(
                self.context.detect(record.text)
            )

            # ----------------------------------------------------------
            # Document gazetteer
            # ----------------------------------------------------------

            candidates.extend(
                gazetteer.detect(record.text)
            )

            # ----------------------------------------------------------
            # spaCy NER
            #
            # spaCy is only a proposal layer. Policy filtering happens
            # below.
            # ----------------------------------------------------------

            candidates.extend(
                self.ner.detect(record.text)
            )

            # ----------------------------------------------------------
            # Policy filtering
            # ----------------------------------------------------------

            candidates = filter_candidates(
                record.text,
                candidates,
                self.config,
            )

            # ----------------------------------------------------------
            # Resolve overlapping candidates
            # ----------------------------------------------------------

            candidates = resolve_spans(candidates)

            # ----------------------------------------------------------
            # Generate replacements
            # ----------------------------------------------------------

            redactions = []

            for candidate in candidates:

                replacement_text = replacement(
                    record.text,
                    candidate,
                    self.config,
                )

                redactions.append(
                    type(
                        "Redaction",
                        (),
                        {
                            "start": candidate.start,
                            "end": candidate.end,
                            "replacement": replacement_text,
                        },
                    )()
                )

                decisions.append(
                    {
                        "record_id": record.record_id,
                        "type": candidate.pii_type,
                        "text": record.text[
                            candidate.start:candidate.end
                        ],
                        "start": candidate.start,
                        "end": candidate.end,
                        "source": candidate.source,
                        "score": candidate.score,
                        "reason": candidate.reason,
                    }
                )

            # ----------------------------------------------------------
            # Optional debugging
            # ----------------------------------------------------------

            # if self.debug and candidates:
            #     self._debug_record(
            #         record,
            #         candidates,
            #         redactions,
            #     )

            # ----------------------------------------------------------
            # Apply redactions to DOCX XML
            # ----------------------------------------------------------

            pkg.replace_record(
                record,
                redactions,
            )

        # --------------------------------------------------------------
        # 7. Save final DOCX
        # --------------------------------------------------------------

        pkg.save(output_path)

        return decisions

    # ------------------------------------------------------------------
    # Gazetteer construction
    # ------------------------------------------------------------------

    def _build_gazetteer(self, records):
        """
        Build a document-local PERSON/ORG gazetteer.

        Only high-confidence semantic entities are seeded.

        Structured PII such as EMAIL/PHONE/ADDRESS is deliberately
        excluded because those have their own detectors.
        """

        seeds = []

        for record in records:

            candidates = self.context.detect(
                record.text
            )

            for candidate in candidates:

                if candidate.pii_type not in {
                    "PERSON",
                    "ORG",
                }:
                    continue

                # Only strong semantic candidates become gazetteer seeds.
                if candidate.score < 0.94:
                    continue

                value = record.text[
                    candidate.start:candidate.end
                ].strip()

                if not value:
                    continue

                seeds.append(
                    (
                        value,
                        candidate.pii_type,
                    )
                )

        return DocumentGazetteer(seeds)

    # ------------------------------------------------------------------
    # Document frequency
    # ------------------------------------------------------------------

    def _document_frequency(self, records):
        """
        Calculate token frequency across the document.

        Used by the spaCy filtering layer to identify very common
        document vocabulary.
        """

        frequency = Counter()

        for record in records:

            tokens = re.findall(
                r"[A-Za-z][A-Za-z'’.-]*",
                record.text.casefold(),
            )

            frequency.update(tokens)

        return frequency

    # ------------------------------------------------------------------
    # Debugging
    # ------------------------------------------------------------------

    def _debug_record(
        self,
        record,
        candidates,
        redactions,
    ):
        """
        Print candidate/redaction information when --debug is enabled.
        """

        print("\n========== REDACTION DEBUG ==========")
        print("RECORD:", record.record_id)
        print("TEXT:", repr(record.text))

        print("\nCANDIDATES:")

        for candidate in candidates:

            original = record.text[
                candidate.start:candidate.end
            ]

            print(
                " ",
                candidate.pii_type,
                "|",
                repr(original),
                "| source =",
                candidate.source,
                "| score =",
                candidate.score,
                "| reason =",
                candidate.reason,
            )

        print("\nREPLACEMENTS:")

        for redaction in redactions:

            original = record.text[
                redaction.start:redaction.end
            ]

            print(
                " ",
                repr(original),
                "->",
                repr(redaction.replacement),
            )

        print("=====================================\n")