import re
import json
from typing import List, Dict
import nltk
from nltk.tokenize import word_tokenize, sent_tokenize
import xml.etree.ElementTree as ET
import pdfplumber
import fitz

import logger

# Download NLTK data
nltk.download('punkt', quiet=True)

def clean_text(text: str) -> str:
    """Clean OCR text by removing artifacts and correcting errors."""
    text = re.sub(r'\bTallyaualas\b|\bTaligualag\b', '', text)
    text = re.sub(r'^\s*\d+\s*$', '', text, flags=re.MULTILINE)
    text = text.replace('Tecgnology', 'Technology').replace('antran', '')
    text = re.sub(r'\s+', ' ', text.strip())
    return text

def count_tokens(text: str) -> int:
    """Count tokens using NLTK word_tokenize."""
    return len(word_tokenize(text))

def parse_provided_text(xml_text: str) -> List[Dict]:
    """Parse provided XML-like text to create pages array."""
    pages = []
    try:
        root = ET.fromstring(xml_text)
        for page_elem in root.findall('.//PAGE'):
            page_id = page_elem.get('id')
            page_number = int(page_id.replace('PAGE', '')) if page_id.startswith('PAGE') else len(pages) + 1
            content_elem = page_elem.find('CONTENT_FROM_OCR')
            if content_elem is not None:
                content = clean_text(content_elem.text or '')
                pages.append({
                    'page_number': page_number,
                    'content': content
                })
    except ET.ParseError:
        # Fallback: Parse text manually if XML is malformed
        page_pattern = re.compile(r'<PAGE(\d+)>\s*<CONTENT_FROM_OCR>(.*?)</CONTENT_FROM_OCR>\s*</PAGE\d+>', re.DOTALL)
        for match in page_pattern.finditer(xml_text):
            page_number = int(match.group(1))
            content = clean_text(match.group(2))
            pages.append({
                'page_number': page_number,
                'content': content
            })
    return pages


def add_heading_to_chunk(chunks:list):
    formatted = []
    try:
        for chunk in chunks:
            header = chunk["header"]
            subheader = chunk["subheader"]
            text = chunk["chunk_text"]

            block = f"[Section: {header}]\n[Subsection: {subheader}]\n{text}"
            #print(f"History: [Section: {header}]\n[Subsection: {subheader}]; content = {text}")
            formatted.append(block)

    except Exception as ex:
        logger.log("add_heading_to_chunk", ex)

    return "\n\n".join(formatted)

def format_chunks_for_gpt(reranked, entries):
    formatted = []
    for (point, _), score in reranked:

        payload = point.payload
        chunk_id = payload.get('chunk_id', '0')
        if entries:
            if  not any(chunk_id in [c["chunk_id"] for c in e["chunks"]] for e in entries.values()):
                header = payload.get('header', 'N/A')
                subheader = payload.get('subheader', 'N/A')
                text = payload.get('text', '').strip()
                block = f"[Section: {header}]\n[Subsection: {subheader}]\n{text}"
                #print(f"[Section: {header}]\n[Subsection: {subheader}]; content = {text}")
                formatted.append(block)
        else:
            header = payload.get('header', 'N/A')
            subheader = payload.get('subheader', 'N/A')
            text = payload.get('text', '').strip()
            block = f"[Section: {header}]\n[Subsection: {subheader}]\n{text}"
            #print(f"[Section: {header}]\n[Subsection: {subheader}]; content = {text}")
            formatted.append(block)

    return "\n\n".join(formatted)

def read_pdf_with_headings(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []

    for page_num, page in enumerate(doc, start=1):
        blocks = page.get_text("dict")["blocks"]
        content = []
        for block in blocks:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                line_text = " ".join(span["text"] for span in line["spans"])
                font_size = line["spans"][0]["size"]
                is_bold = "bold" in line["spans"][0]["font"].lower()
                content.append((line_text.strip(), font_size, is_bold))

        pages.append({
            "page_number": page_num,
            "lines": content
        })

    return pages

def read_pdf_file(pdf_path: str) -> List[Dict]:
    """Read PDF file to create pages array."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            content = clean_text(page.extract_text() or '')
            pages.append({
                'page_number': page_num,
                'content': content
            })
    return pages

def is_heading(line: str) -> bool:
    """Determine if a line is a heading."""
    line = line.strip()
    if not line:
        return False
    if line.startswith('**') and line.endswith('**'):
        return True
    numbered_pattern = re.compile(r'^(?:\d+\.?\s*|(?:\d+\.\d+\.?\s*))([^\n]+)$')
    if numbered_pattern.match(line):
        return True
    if len(line) < 50 and (line.istitle() or line.isupper()):
        return True
    if len(line) < 50 and line not in ['.', ',', ';']:
        return True
    return False

def extract_sections(pages: List[Dict]) -> List[Dict]:
    """Extract sections from page content."""
    sections = []
    current_section = None
    current_content = []
    current_pages = []

    for page in pages:
        page_num = page['page_number']
        content = page['content']
        lines = content.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if is_heading(line):
                if current_section:
                    sections.append({
                        'title': current_section,
                        'content': ' '.join(current_content).strip(),
                        'pages': current_pages
                    })
                    current_content = []
                    current_pages = []

                current_section = re.sub(r'\*\*(.+?)\*\*', r'\1', line).strip()
                current_pages.append(page_num)
            else:
                if current_section:
                    current_content.append(line)
                else:
                    current_section = 'Document Title'
                    current_content.append(line)
                    current_pages.append(page_num)

    if current_section and current_content:
        sections.append({
            'title': current_section,
            'content': ' '.join(current_content).strip(),
            'pages': current_pages
        })

    return sections

def create_chunks(sections: List[Dict], max_tokens: int = 532) -> List[Dict]:
    """Create chunks with max 532 tokens."""
    chunks = []
    target_chunk_size = 400

    for section in sections:
        section_title = section['title']
        content = section['content']
        pages = section['pages']
        sentences = sent_tokenize(content)
        current_chunk_sentences = []
        current_chunk_tokens = 0
        chunk_count = 1

        title_tokens = count_tokens(f"**{section_title}**")

        for sentence in sentences:
            sentence_tokens = count_tokens(sentence)
            if current_chunk_tokens + sentence_tokens + title_tokens > max_tokens:
                if current_chunk_sentences:
                    chunk_content = f"**{section_title}**\n{' '.join(current_chunk_sentences)}"
                    chunks.append({
                        'title': f'{section_title} (Part {chunk_count})',
                        'content': chunk_content,
                        'metadata': {
                            'section': section_title,
                            'pages': pages,
                            'token_count': count_tokens(chunk_content)
                        }
                    })
                    current_chunk_sentences = []
                    current_chunk_tokens = 0
                    chunk_count += 1

            current_chunk_sentences.append(sentence)
            current_chunk_tokens += sentence_tokens

        if current_chunk_sentences:
            chunk_content = f"**{section_title}**\n{' '.join(current_chunk_sentences)}"
            chunks.append({
                'title': f'{section_title} (Part {chunk_count})',
                'content': chunk_content,
                'metadata': {
                    'section': section_title,
                    'pages': pages,
                    'token_count': count_tokens(chunk_content)
                }
            })


    return chunks

# Parse provided text
#pages = parse_provided_text(xml_text)

# Alternative: Read from PDF (uncomment and provide path)


# Process chunks


#chunks = create_chunks(sections, max_tokens=532)
#print(f"Chunks = {chunks}")
#print(f"Chunks = {chunks}")