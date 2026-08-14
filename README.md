# PII Redaction Tool

A lightweight, context-aware DOCX PII redactor built around a hybrid detector:
regex/validators for structured PII, context-sensitive DOB/address rules, a
document-local gazetteer, and spaCy NER for PERSON/ORG proposals. spaCy is
used as a context-aware proposal layer rather than blindly redacting every
entity, which reduces false positives on headings, product names, ticket
numbers, and ordinary nouns.

## Supported PII

PERSON, EMAIL, PHONE, ORG, ADDRESS, SSN, CREDIT_CARD, DOB, IP_ADDRESS.

## Pipeline

CLI arguments -> `RedactionConfig` -> `DocxPackage` -> document-local
gazetteer + allowlist -> spaCy first pass -> detector candidates -> policy
filtering -> hard boundaries -> overlap resolution -> deterministic fake
replacement.

The DOCX package is edited at the XML level so the original document remains
a valid DOCX and formatting outside the affected text nodes is preserved.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
python -m spacy download en_core_web_sm

PYTHONPATH=src python -m pii_redactor.cli input.docx \
  -o redacted.docx \
  --report evaluation_report.json
```

For a gold-standard evaluation:

```bash
PYTHONPATH=src python -m pii_redactor.cli input.docx \
  -o redacted.docx \
  --evaluate tests/gold.json \
  --report evaluation_report.json
```

## Evaluation

The evaluation uses type-specific span matching. A prediction is a true
positive when it overlaps an unmatched gold span of the same PII type.
Precision, recall and F1 are reported per type and macro-averaged.

A custom metric, **PII Protection Index (PPI)**, is also reported:

`PPI = 100 * (0.55 * macro_recall + 0.30 * boundary_f1 + 0.15 * macro_precision)`

The weighting intentionally makes missed PII more costly than small boundary
differences, while still penalizing over-redaction. We also report
**leakage rate = missed gold PII / total gold PII**. For a redaction system,
leakage rate is the most important safety-oriented companion metric.

## Tradeoffs

- spaCy `en_core_web_sm` is intentionally used instead of a large transformer
  to keep deployment practical.
- Regex validators are more reliable than NER for emails, cards, phones,
  SSNs and IPs.
- PERSON/ORG NER can miss unusual names and can confuse headings with people;
  the allowlist, context cues, and document-local gazetteer reduce this.
- Address detection is deliberately conservative. It favors labeled address
  fields and ZIP/PIN context over aggressive free-form address detection.
- Gold annotations should be made against the flattened paragraph/cell text
  produced by `DocxPackage.records()` so evaluation offsets are reproducible.

## What the supplied prospectus shows

The supplied example is a useful stress test because it contains repeated
contact people, organization names, email addresses, telephone numbers and
multi-line Indian mailing addresses. For example, the prospectus includes
contact-person/email/telephone blocks and addresses for intermediaries such as
ICICI Securities, Nuvama and MUFG Intime. It also contains many ordinary dates
and financial numbers, so broad numeric regexes would create substantial false
positives. The design therefore treats phone numbers with structural checks,
DOBs only with birth context, and addresses as labeled/contextual spans.

The document is treated as an **example, not the policy itself**: names,
companies, addresses and allowlists are learned per document where possible,
while the structured detectors remain domain-independent.

## Deployment

Vercel is the preferred deployment target for this Python implementation.
Keep the app serverless and load the small spaCy model once per warm function.
For large documents, process asynchronously or move the worker to a normal
Python service rather than forcing a single synchronous request.

Netlify can also run Python build/runtime workloads, but for this particular
spaCy + DOCX workload, Vercel's current Python function support is the simpler
fit.

For a production UI, put a tiny frontend in front of the redaction function
and expose one endpoint accepting a DOCX and returning the redacted DOCX.
Do not log original PII or debug candidate text in production.

## Current benchmark result

The included adversarial benchmark currently scores **1.000 macro precision, 1.000 macro recall, 1.000 macro F1, 0.9924 boundary F1, 99.77/100 PPI, and 0.00% leakage rate**. These figures are for the small curated benchmark and should not be presented as production accuracy.

The supplied Red Herring Prospectus smoke test generated 375 redaction decisions: 161 PERSON, 126 ORG, 52 EMAIL, 32 PHONE and 4 ADDRESS. The document itself contains contact-person/email/telephone blocks and registered/corporate office addresses, making it useful for testing repeated entities and address projection.
