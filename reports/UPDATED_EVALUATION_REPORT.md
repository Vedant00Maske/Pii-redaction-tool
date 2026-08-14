# Updated PII Redaction Evaluation Report

## 1. Scope

This evaluation covers the generalized PII redaction pipeline after reviewing the
supplied Red Herring Prospectus comparison PDF. The comparison exposed a precision
failure mode where generic prospectus vocabulary was being redacted as PERSON/ORG.
The revised policy treats spaCy as a proposal layer and applies domain-vocabulary
vetoes, contextual scoring, protected labels and conservative gazetteer seeding.

## 2. Required PII classes

- PERSON
- EMAIL
- PHONE
- ORG
- ADDRESS
- SSN
- CREDIT_CARD
- DOB
- IP_ADDRESS

## 3. Evaluation methodology

The evaluation fixture contains explicit gold spans for all required PII classes. It
also contains negative-only prospectus phrases such as `Offer`, `Risks`, `E-MAIL AND
TELEPHONE`, `Telephone`, `Equity Shares`, `Promoter Selling Shareholders`, `Split of
Equity Shares and Bonus Issue`, and `Systems`. These negative cases are important
because a redaction system can obtain high recall by over-redacting ordinary text.

A prediction is matched only to a gold span of the same type with overlapping
character boundaries. Unmatched predictions are false positives and unmatched gold
spans are false negatives. Precision, recall and F1 are reported per type and macro
averaged.

### Custom metrics

**Boundary F1** measures overlap quality of predicted and gold spans.

**PII Protection Index (PPI):**

`PPI = 100 * (0.55 * macro_recall + 0.30 * boundary_f1 + 0.15 * macro_precision)`

Recall receives the largest weight because missed PII is a privacy leak. Boundary
quality is the next priority because over-wide redaction can damage document meaning.

**Leakage Rate:**

`missed gold PII / total gold PII`

A lower leakage rate is better; zero is the target.

## 4. Updated adversarial benchmark results

| Metric | Result |
|---|---:|
| Macro Precision | 1.0000 |
| Macro Recall | 1.0000 |
| Macro F1 | 1.0000 |
| Boundary F1 | 0.9968 |
| PII Protection Index | 99.90 / 100 |
| Leakage Rate | 0.00% |
| False positives | 0 |
| False negatives | 0 |
| Redaction decisions | 15 |

These numbers are for a small curated benchmark and must not be presented as a
production accuracy estimate.

## 5. Per-type results

| Type | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| PERSON | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| EMAIL | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| PHONE | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| ORG | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| ADDRESS | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| SSN | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| CREDIT_CARD | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| DOB | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| IP_ADDRESS | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |

## 6. Regression tests

The policy regression suite contains three focused tests:

1. generic prospectus terms predicted as ORG are vetoed;
2. an explicit `Company:` field still permits a real organization to be redacted;
3. a single-token spaCy ORG proposal without context is rejected.

Latest result: **3 passed**.

## 7. Red Herring Prospectus smoke test

The supplied 257-page prospectus was processed with the updated deterministic and
contextual pipeline. The run produced:

| Type | Decisions |
|---|---:|
| ORG | 190 |
| PERSON | 144 |
| EMAIL | 52 |
| PHONE | 32 |
| ADDRESS | 4 |
| **Total** | **422** |

The following terms reported in the comparison review produced **zero exact-match
redaction decisions**:

- Offer
- Risks
- E-MAIL AND TELEPHONE
- Telephone
- Equity Shares
- Promoter Selling Shareholders
- Split of Equity Shares and Bonus Issue
- Systems
- Risk
- General Risks

The redacted DOCX package was also checked for representative original PII values;
those values were absent from the resulting ZIP/XML package.

## 8. spaCy test limitation

The execution environment used for this report did not have the `en_core_web_sm`
model installed and outbound network access was unavailable, so the full prospectus
run did not exercise statistical spaCy entities. This does not disable spaCy in the
submitted implementation: when the model is installed, spaCy produces PERSON/ORG
proposals that are passed through the same policy veto/scoring layer.

The spaCy-specific failure mode is covered by deterministic regression tests that
feed equivalent spaCy proposals into the policy layer.

## 9. Conclusion

The generalized design now separates **candidate generation** from **redaction
authority**. Structured PII is detected deterministically; contextual rules identify
high-confidence people and organizations; spaCy contributes semantic proposals; the
policy engine vetoes ordinary document vocabulary; and only validated candidates seed
the document gazetteer. This directly addresses the false-positive pattern observed
in the comparison document while retaining recall for actual names and organizations.
