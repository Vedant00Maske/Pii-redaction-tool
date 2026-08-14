from __future__ import annotations
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from copy import deepcopy
from docx import text
from lxml import etree
from numpy import record
from .models import TextRecord

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}
XML = f"{{{W_NS}}}t"

class DocxPackage:
    """Low-level DOCX ZIP reader/writer.

    It flattens each paragraph/cell into a TextRecord while retaining the
    exact XML text nodes needed to project redactions back into the package.
    """

    def __init__(self, path: str):
        self.path = Path(path)
        self.files = {}
        self.root = None

    def open(self):
        with ZipFile(self.path, "r") as z:
            for name in z.namelist():
                self.files[name] = z.read(name)
        self.root = etree.fromstring(self.files["word/document.xml"])
        return self

    def records(self):
        records = []
        idx = 0
        for p in self.root.xpath(".//w:p", namespaces=NS):
            texts = p.xpath(".//w:t", namespaces=NS)
            if not texts:
                continue
            value = "".join(t.text or "" for t in texts)
            if not value.strip():
                continue
            # A paragraph is the safest redaction unit. Word can split a
            # person's name across multiple runs, so detector offsets are
            # calculated against this flattened value.
            node_paths = tuple(self._node_path(t) for t in texts)
            in_table = bool(p.xpath("ancestor::w:tbl", namespaces=NS))
            records.append(TextRecord(
                record_id=f"r{idx}", text=value,
                xml_path="word/document.xml",
                node_paths=node_paths, table=in_table
            ))
            idx += 1
        return records

    def _node_path(self, node):
        # Stable positional path relative to document root.
        parts = []
        cur = node
        while cur is not self.root:
            parent = cur.getparent()
            parts.append(parent.index(cur))
            cur = parent
        return tuple(reversed(parts))

    def _node_by_path(self, path):
        node = self.root
        for index in path:
            node = node[index]
        return node

    def replace_record(self, record: TextRecord, redactions):
        """Rewrite a paragraph's text while preserving run properties.

        The first text node receives the transformed text; later text nodes
        are emptied. This intentionally favors correctness and formatting
        preservation over keeping the original run segmentation.
        """
        nodes = [self._node_by_path(p) for p in record.node_paths]
        if not nodes:
            return

        text = record.text
        out = []
        cursor = 0
        for r in sorted(redactions, key=lambda x: x.start):
            out.append(text[cursor:r.start])
            out.append(r.replacement)
            cursor = r.end
        out.append(text[cursor:])
        transformed = "".join(out)
        if self.debug:
            print("\n DOCX REPLACE ")
            print("RECORD:", record.record_id)
            print("BEFORE:", record.text)
            print("AFTER :", new_text)

        nodes[0].text = transformed
        for n in nodes[1:]:
            n.text = ""

    def save(self, output_path: str):
        # Hyperlink field codes can retain the original email in w:instrText
        # even after the visible w:t text has been redacted. Sanitize those
        # non-visible XML fields too, otherwise the DOCX package can leak PII.
        import re
        for node in self.root.xpath(".//w:instrText", namespaces=NS):
            if node.text:
                node.text = re.sub(
                    r"([A-Z0-9._%+-]+)@([A-Z0-9.-]+\.[A-Z]{2,})",
                    lambda m: "redacted@example.com",
                    node.text, flags=re.I
                )
        self.files["word/document.xml"] = etree.tostring(
            self.root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
        with ZipFile(output_path, "w", ZIP_DEFLATED) as z:
            for name, data in self.files.items():
                z.writestr(name, data)
