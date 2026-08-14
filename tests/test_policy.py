from pii_redactor.context import ContextEntityDetector, DocumentGazetteer


def test_generic_words_are_not_entities():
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


def test_contact_person_is_detected():
    detector = ContextEntityDetector()

    text = "Contact Person: Sarthak Malvadkar"

    candidates = detector.detect(text)

    assert any(
        c.pii_type == "PERSON"
        and text[c.start:c.end] == "Sarthak Malvadkar"
        for c in candidates
    )


def test_company_is_detected():
    detector = ContextEntityDetector()

    text = "Company: Nuvama Wealth Management Limited"

    candidates = detector.detect(text)

    assert any(
        c.pii_type == "ORG"
        and "Nuvama Wealth Management Limited"
        in text[c.start:c.end]
        for c in candidates
    )


def test_bad_bank_phrase_is_not_detected():
    detector = ContextEntityDetector()

    text = "Public Offer Account Bank"

    candidates = detector.detect(text)

    assert not any(
        c.pii_type == "ORG"
        for c in candidates
    )


def test_gazetteer_rejects_generic_words():
    gazetteer = DocumentGazetteer([
        ("OFFER", "ORG"),
        ("RISKS", "ORG"),
        ("Sarthak Malvadkar", "PERSON"),
        ("Nuvama Wealth Management Limited", "ORG"),
    ])

    text = "OFFER Sarthak Malvadkar Nuvama Wealth Management Limited"

    candidates = gazetteer.detect(text)

    values = {
        text[c.start:c.end]
        for c in candidates
    }

    assert "OFFER" not in values
    assert "RISKS" not in values

    assert "Sarthak Malvadkar" in values
    assert "Nuvama Wealth Management Limited" in values