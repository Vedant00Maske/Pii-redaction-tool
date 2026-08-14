# PII Redaction Evaluation Report

## 1. Test setup

- Input: Red Herring Prospectus / ticket log DOCX
- Detector stack: regex + validators + context rules + document gazetteer + spaCy NER
- spaCy model: `en_core_web_sm`
- Gold standard: manually annotated PII spans in the flattened DOCX records
- Matching: same-type span overlap
- Primary metrics: precision, recall, F1
- Custom metric: PII Protection Index (PPI)
- Safety metric: leakage rate

## 2. Results

Fill this table from `evaluation_report.json` after running the tool.

| PII type | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| PERSON | | | | | | |
| EMAIL | | | | | | |
| PHONE | | | | | | |
| ORG | | | | | | |
| ADDRESS | | | | | | |
| SSN | | | | | | |
| CREDIT_CARD | | | | | | |
| DOB | | | | | | |
| IP_ADDRESS | | | | | | |

### Aggregate

- Macro precision:
- Macro recall:
- Macro F1:
- Boundary F1:
- **PII Protection Index (PPI):**
- **Leakage rate:**

## 3. Interpretation

The most important failure mode is false negatives because an undetected PII
value remains exposed. Review every FN manually. Precision matters because
over-redacting ordinary document content reduces utility and can corrupt
meaning.

## 4. Error analysis

Record representative false positives and false negatives by detector source:
`regex`, `date+birth-context`, `address-cue`, `gazetteer`, and `spacy-ner`.
Use these examples to tune the allowlist, context cues, validators and
confidence threshold.
