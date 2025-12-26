import spacy
import re
import  process_file as pf
import logging
from keybert import KeyBERT

# Configure logging for debugging
logging.basicConfig(level=logging.DEBUG, format='%(message)s')

# Load spaCy model
nlp = spacy.load("en_core_web_sm")
def count_tokens(text):
    return len([token for token in nlp(text)])

def split_large_sentence(sentence, max_tokens=400):
    doc = nlp(sentence)
    token_count = count_tokens(sentence)
    if token_count <= max_tokens:
        return [sentence]

    if '\n' in sentence:
        parts = sentence.split('\n')
        result = []
        for part in parts:
            part = part.strip()
            if part:
                result.extend(split_large_sentence(part, max_tokens))
        return result

    if ',' in sentence:
        parts = sentence.split(',')
        result = []
        current = []
        current_tokens = 0
        for part in parts:
            part = part.strip()
            part_tokens = count_tokens(part)
            if current_tokens + part_tokens + 1 > max_tokens and current:
                result.append(', '.join(current))
                current = [part]
                current_tokens = part_tokens
            else:
                current.append(part)
                current_tokens += part_tokens + 1
        if current:
            result.append(', '.join(current))
        return result

    tokens = [token.text for token in doc][:max_tokens]
    return [' '.join(tokens)]

def split_content_to_chunks(content_lines, header, subheader, target_chunk_size):
    text = '\n'.join(content_lines).strip()
    if not text:
        return []

    doc = nlp(text)
    sentences = [sent.text.strip() for sent in doc.sents if sent.text.strip()]

    chunks = []
    current_chunk = []
    current_token_count = 0

    for sentence in sentences:
        splits = split_large_sentence(sentence, target_chunk_size)
        for part in splits:
            part_tokens = count_tokens(part)
            if current_token_count + part_tokens > target_chunk_size and current_chunk:
                chunk_text = '\n'.join(current_chunk)
                full_chunk = '\n'.join(filter(None, [header, subheader, chunk_text]))
                chunks.append(full_chunk)
                current_chunk = []
                current_token_count = 0
            current_chunk.append(part)
            current_token_count += part_tokens

    if current_chunk:
        chunk_text = '\n'.join(current_chunk)
        full_chunk = '\n'.join(filter(None, [header, subheader, chunk_text]))
        chunks.append(full_chunk)

    return chunks

def chunk_text_by_headers(raw_text, target_chunk_size=400):
    lines = raw_text.strip().split('\n')

    chunks = []
    current_primary_header = None
    current_subheader = None

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.isdigit():
            i += 1
            continue

        if line.startswith('# ') and line.endswith(' #'):
            current_primary_header = line
            current_subheader = None
            i += 1
            continue

        elif line.startswith('## ') and line.endswith(' ##'):
            temp_subheader = line
            temp_buffer = []
            i += 1
            while i < len(lines):
                next_line = lines[i].strip()
                if next_line.startswith('# ') and next_line.endswith(' #'):
                    break
                if next_line.startswith('## ') and next_line.endswith(' ##'):
                    break
                if next_line:
                    temp_buffer.append(next_line)
                i += 1
            if temp_buffer:
                sub_chunks = split_content_to_chunks(temp_buffer, current_primary_header, temp_subheader, target_chunk_size)
                chunks.extend(sub_chunks)

        else:
            content_lines = []
            while i < len(lines):
                content_line = lines[i].strip()
                if content_line.startswith('# ') and content_line.endswith(' #'):
                    break
                if content_line.startswith('## ') and content_line.endswith(' ##'):
                    break
                if content_line:
                    content_lines.append(content_line)
                i += 1
            if content_lines:
                content_chunks = split_content_to_chunks(content_lines, current_primary_header, None, target_chunk_size)
                chunks.extend(content_chunks)

    return chunks

from difflib import SequenceMatcher

kw_model = KeyBERT("all-MiniLM-L6-v2")

def is_similar(a, b, threshold=0.8):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio() > threshold

def generate_tags(text, top_n=5):
    """
    Generate semantic tags using KeyBERT from the full text (including headers).
    Deduplicate similar keywords within the same chunk.
    """
    raw_keywords = kw_model.extract_keywords(
        text,
        keyphrase_ngram_range=(1, 2),
        stop_words='english',
        use_mmr=True,
        diversity=0.7,
        top_n=top_n * 2  # buffer for deduplication
    )

    unique_keywords = []
    for kw, _ in raw_keywords:
        if not any(is_similar(kw, existing_kw) for existing_kw in unique_keywords):
            unique_keywords.append(kw)
        if len(unique_keywords) >= top_n:
            break

    return ",".join(unique_keywords)





#raw_text =  pf.read_pdf_file_with_header_advance(r"D:\Profiles\Amol\Desktop\ClonaDesk\Antraweb HR Policy.pdf")
raw_text =  pf.read_pdf_file_with_header_advance(r"D:\Profiles\Amol\Desktop\ClonaDesk\Smart.pdf")
#print(f"raw_text = {raw_text}")
chunks = chunk_text_by_headers(raw_text)

#Print results
for i, chunk in enumerate(chunks, 1):
    print(f"\nChunk {i}:")
    print(chunk)
    print(f"Token count: {len([token for token in nlp(chunk)])}")
    print(f"keywords = {generate_tags(chunk)} ")