#!/usr/bin/env bash
set -e
python -m spacy download en_core_web_sm
PYTHONPATH=src python -m pii_redactor.cli sample/sample_ticket.docx -o sample/redacted_sample.docx --report reports/sample_report.json
