import json
import os
import tempfile
from pathlib import Path

from flask import Flask, render_template, request, send_file

from pii_redactor.config import RedactionConfig
from pii_redactor.pipeline import RedactionPipeline


MAX_FILE_SIZE = 4 * 1024 * 1024  # 4 MB

BASE_DIR = Path(__file__).resolve().parents[3]

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "web" / "templates"),
    static_folder=str(BASE_DIR / "web" / "static"),
)

app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/redact")
def redact():
    uploaded = request.files.get("file")

    if uploaded is None:
        return {"error": "Please select a DOCX file."}, 400

    if not uploaded.filename:
        return {"error": "Please select a DOCX file."}, 400

    if not uploaded.filename.lower().endswith(".docx"):
        return {"error": "Only DOCX files are supported."}, 400

    temp_dir = tempfile.mkdtemp()

    try:
        temp_dir = Path(temp_dir)

        input_path = temp_dir / "input.docx"
        output_path = temp_dir / "redacted.docx"

        uploaded.save(input_path)

        config = RedactionConfig().validate()

        pipeline = RedactionPipeline(
            config=config,
            debug=False,
        )

        decisions = pipeline.redact(
            str(input_path),
            str(output_path),
        )

        return send_file(
            output_path,
            as_attachment=True,
            download_name="redacted_document.docx",
            mimetype=(
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
        )

    except Exception as exc:
        return {
            "error": f"Redaction failed: {exc}"
        }, 500


@app.errorhandler(413)
def file_too_large(error):
    return {
        "error": "File is too large. Maximum allowed size is 4 MB."
    }, 413