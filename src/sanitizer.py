import re


class Sanitizer:
    @staticmethod
    def sanitize(text: str) -> str:
        if not text:
            return text
        text = re.sub(r'(token|password|secret|api_key)\s*=\s*[^\s,;]+', r'\1=***', text, flags=re.IGNORECASE)
        text = re.sub(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', '***@***.***', text)
        return text
