import zipfile
import re
import sys


def extract_docx_text(path):
    with zipfile.ZipFile(path) as z:
        parts = []

        for name in z.namelist():
            if name.endswith(".xml"):
                try:
                    parts.append(
                        z.read(name).decode(
                            "utf-8",
                            errors="ignore"
                        )
                    )
                except Exception:
                    pass

        return "\n".join(parts)


original = sys.argv[1]
redacted = sys.argv[2]

before = extract_docx_text(original)
after = extract_docx_text(redacted)


emails = set(
    re.findall(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        before,
    )
)

print("\nEMAIL LEAK CHECK")
print("================")

for email in sorted(emails):
    if email.casefold() in after.casefold():
        print("LEAK:", email)
    else:
        print("OK:  ", email)