from pii_redactor.config import RedactionConfig
from pii_redactor.context import ContextEntityDetector
from pii_redactor.ner import SpacyNerDetector


def test_generic_document_words_are_not_context_entities():
    detector = ContextEntityDetector()

    text = """
    OFFER
    RISKS
    GENERAL RISKS
    E-MAIL AND TELEPHONE
    SYSTEMS
    ISSUE
    """

    candidates = detector.detect(text)

    values = {
        text[c.start:c.end].casefold()
        for c in candidates
    }

    assert "offer" not in values
    assert "risks" not in values
    assert "systems" not in values
    assert "issue" not in values


def test_real_person_context_is_detected():
    detector = ContextEntityDetector()

    text = "Contact Person: Sarthak Malvadkar"

    candidates = detector.detect(text)

    assert any(
        c.pii_type == "PERSON"
        and text[c.start:c.end] == "Sarthak Malvadkar"
        for c in candidates
    )


def test_real_org_is_detected():
    detector = ContextEntityDetector()

    text = "Company: Nuvama Wealth Management Limited"

    candidates = detector.detect(text)

    assert any(
        c.pii_type == "ORG"
        and "Nuvama Wealth Management Limited"
        in text[c.start:c.end]
        for c in candidates
    )