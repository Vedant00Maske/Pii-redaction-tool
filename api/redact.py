from http.server import BaseHTTPRequestHandler
import json

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = {
            "service": "PII Redaction Tool",
            "status": "ok",
            "message": "POST a DOCX to the redaction endpoint in the production adapter."
        }
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)
