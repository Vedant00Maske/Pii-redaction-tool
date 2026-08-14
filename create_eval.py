from docx import Document
from pathlib import Path
import json,re
root=Path('/mnt/data/pii_redaction_tool')
texts=[
"Contact person: Rashi Patil | Email: rashi.patil@gmail.com | Phone: +91 9876543210",
"Company: Acme Technologies Private Limited | Address: 21 MG Road, Bengaluru, Karnataka 560001",
"Date of Birth: 14/06/2002 | SSN: 123-45-6789 | Card: 4111 1111 1111 1111 | IP: 192.168.1.10",
"Order 123456 and Ticket 987654 are not PII.",
"Customer: Rohan Dey | Email: rohan.dey@example.org | Mobile: +1 (415) 555-0198",
"Registered Office: 10 Market Street, Pune, Maharashtra 411001",
]
doc=Document()
for t in texts: doc.add_paragraph(t)
path=root/'sample/evaluation_fixture.docx'; doc.save(path)
# Gold spans manually defined from the text itself; no detector output is used.
types=[('PERSON','Rashi Patil'),('EMAIL','rashi.patil@gmail.com'),('PHONE','+91 9876543210'),('ORG','Acme Technologies Private Limited'),('ADDRESS','21 MG Road, Bengaluru, Karnataka 560001'),('DOB','14/06/2002'),('SSN','123-45-6789'),('CREDIT_CARD','4111 1111 1111 1111'),('IP_ADDRESS','192.168.1.10'),('PERSON','Rohan Dey'),('EMAIL','rohan.dey@example.org'),('PHONE','+1 (415) 555-0198'),('ADDRESS','10 Market Street, Pune, Maharashtra 411001')]
gold={}
for rid,text in enumerate(texts):
    xs=[]
    for typ,val in types:
        if val in text:
            xs.append({'start':text.index(val),'end':text.index(val)+len(val),'type':typ})
    gold[f'r{rid}']=xs
(root/'tests/eval_gold.json').write_text(json.dumps(gold,indent=2),encoding='utf-8')
print(path)
