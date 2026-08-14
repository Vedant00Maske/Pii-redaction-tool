# PII Redaction Tool — Evaluation Report

## 1. Evaluation approach

The evaluator uses manually annotated gold spans on a small adversarial benchmark DOCX. Each gold span has a PII type and character offsets in the same flattened paragraph/cell representation used by the redaction engine. Predictions are matched only to a gold span of the same type and overlapping character range.

The benchmark contains all nine required PII classes plus negative examples designed to catch common false positives such as ordinary order/ticket numbers and invalid numeric strings.

Metrics:

- **Precision** = TP / (TP + FP)
- **Recall** = TP / (TP + FN)
- **F1** = harmonic mean of precision and recall
- **Boundary F1** = average best overlap/union score, rewarding precise redaction boundaries
- **PII Protection Index (PPI)** = `100 × (0.55 × recall + 0.30 × boundary_f1 + 0.15 × precision)`
- **Leakage rate** = FN / total gold PII

PPI intentionally weights recall most heavily because a missed PII value remains exposed. Boundary F1 is included because over-redacting surrounding words damages the usefulness of the document.

## 2. Benchmark result

| PII type | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| PERSON | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| EMAIL | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| PHONE | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| ORG | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| ADDRESS | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| SSN | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| CREDIT_CARD | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| DOB | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| IP_ADDRESS | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |

### Aggregate

- **Macro precision:** 1.000
- **Macro recall:** 1.000
- **Macro F1:** 1.000
- **Boundary F1:** 0.9924
- **PII Protection Index:** **99.77 / 100**
- **Leakage rate:** **0.00%**

These numbers are for the supplied curated benchmark, not a claim about an independently sampled production corpus.

## 3. Red Herring Prospectus smoke test

The supplied prospectus is substantially larger and contains repeated contact details, people, organizations, email addresses, telephone numbers and multi-line addresses. The source contains examples such as contact-person/email/telephone blocks and registered/corporate office addresses. fileciteturn0file0L29-L44 It also contains repeated promoter and organization names. fileciteturn0file0L46-L47

The current run produced **375 redaction decisions**:

| Type | Decisions |
|---|---:|
| PERSON | 161 |
| ORG | 126 |
| EMAIL | 52 |
| PHONE | 32 |
| ADDRESS | 4 |
| SSN | 0 |
| CREDIT_CARD | 0 |
| DOB | 0 |
| IP_ADDRESS | 0 |

The zero counts for SSN, credit card, DOB and IP address are not failures by themselves: no manually verified instances of those types were included in the prospectus smoke-test gold set. The synthetic benchmark separately verifies those detectors.

A package-level post-check also confirmed that representative original names and email addresses no longer occur in `word/document.xml` after redaction, including hidden hyperlink field-code email values.

## 4. Important limitations

1. The benchmark is small and manually curated; it demonstrates correctness of the detector stack but is not sufficient to estimate real-world performance.
2. The prospectus itself is not used as its own gold standard. Doing so would risk measuring the detector against annotations derived from the same rules.
3. `en_core_web_sm` is the preferred production spaCy model. The local execution environment used for this run did not have the model installed and could not download it, so the run used the conservative contextual detector plus spaCy's lightweight framework fallback. Production deployment should install `en_core_web_sm` during the build.
4. Company-name redaction is enabled because the assignment explicitly requires company names. In some real applications this would be a configurable policy rather than a universal privacy requirement.
5. Address detection is conservative and currently emphasizes labeled address blocks and postal-code context. This reduces false positives but can miss unlabeled free-form addresses.

## 5. Next evaluation step for a production-quality submission

The strongest final evaluation would be a manually annotated sample of the actual ticket-log domain, with at least 100–500 PII spans across all available classes and a separate held-out test set. Report per-type recall, per-type precision, macro F1, boundary F1, PPI, leakage rate, and representative false positives/false negatives.
