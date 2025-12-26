import  re


def normalize_text(text: str) -> str:
    # Lowercase
    text = text.lower()
    # Remove punctuation (keep alphanumeric and spaces)
    text = re.sub(r'[^a-z0-9\s]', '', text)
    # Strip leading/trailing whitespace and reduce multiple spaces to single space
    text = ' '.join(text.split())
    return text
