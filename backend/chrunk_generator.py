import spacy
import tiktoken
from typing import List, Tuple
import re
from transformers import AutoTokenizer
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTChar
from collections import Counter
from difflib import SequenceMatcher
from keybert import KeyBERT

from utility import normalize_text

kw_model = KeyBERT("all-MiniLM-L6-v2")
nlp = spacy.load("en_core_web_sm")


# Load the tokenizer for your specific model
#tokenizer = AutoTokenizer.from_pretrained('all-MiniLM-L6-v2')

encoding = tiktoken.encoding_for_model("text-embedding-3-small")
#tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")


MAX_CHUNK_TOKENS = 512
OVERLAP_TOKENS = 50  # Optional context overlap between chunks

def split_into_paragraphs(text):
    return re.split(r'\n\s*\n', text.strip())


def split_into_sentences(paragraph):
    sentence_endings = re.compile(r'(?<=[.!?])\s+')
    return sentence_endings.split(paragraph.strip())


def num_tokens_gpt(text):
     return len(encoding.encode(text))

#def num_tokens(text: str):
#    return len(tokenizer.encode(text, add_special_tokens=True))

def split_long_text(text, max_tokens=MAX_CHUNK_TOKENS):
    tokens = encoding.encode(text)
    chunks = []
    for i in range(0, len(tokens), max_tokens):
        chunk_tokens = tokens[i:i + max_tokens]
        chunks.append(encoding.decode(chunk_tokens))
    return chunks


def chunk_text_safe(text, max_tokens=MAX_CHUNK_TOKENS, overlap_tokens=OVERLAP_TOKENS, verbose=False):
    paragraphs = split_into_paragraphs(text)
    chunks = []
    current_chunk = ""
    current_tokens = 0

    for para in paragraphs:
        sentences = split_into_sentences(para)

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            sentence_tokens = num_tokens_gpt(sentence)

            if sentence_tokens > max_tokens:
                # Flush current chunk
                if current_chunk:
                    chunks.append(current_chunk.strip())
                    current_chunk = ""
                    current_tokens = 0

                # Split the long sentence
                if verbose:
                    print(f"Splitting long sentence: {sentence}")
                chunks.extend(split_long_text(sentence, max_tokens))
                continue

            if current_tokens + sentence_tokens <= max_tokens:
                current_chunk += " " + sentence
                current_tokens += sentence_tokens
            else:
                chunks.append(current_chunk.strip())

                # Optional: retain overlap context
                if overlap_tokens > 0:
                    overlap_chunk = encoding.encode(current_chunk)[-overlap_tokens:]
                    current_chunk = encoding.decode(overlap_chunk) + " " + sentence
                    current_tokens = num_tokens_gpt(current_chunk)
                else:
                    current_chunk = sentence
                    current_tokens = sentence_tokens

    if current_chunk:
        chunks.append(current_chunk.strip())

    return chunks


from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)

from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)
from transformers import AutoTokenizer


def chunk_text_with_langchain(
    text,
    method: str = "recursive",         # Options: "token", "recursive", "markdown"
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",  # Only needed for token counting
    max_tokens: int = 512,
    overlap_tokens: int = 50,
    verbose: bool = False
):
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    splitter = None
    chunks = []

    if verbose:
        print(f"\nðŸ“˜ Chunking with method: '{method}' | Model: {model_name}")
        print(f"Max tokens: {max_tokens} | Overlap tokens: {overlap_tokens}")

    if method == "token":
        splitter = TokenTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "recursive":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "markdown":
        splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[
            ("#", "Header 1"), ("##", "Header 2")
        ])
        docs = splitter.split_text(text)
        chunks = [doc.page_content for doc in docs]

    else:
        raise ValueError(f"Unsupported method '{method}'. Use 'token', 'recursive', or 'markdown'.")

    if verbose:
        print(f"\nðŸ“Š Total Chunks: {len(chunks)}\n" + "-" * 60)
        for i, chunk in enumerate(chunks):
            tokens = tokenizer.encode(chunk, add_special_tokens=False)
            print(f"ðŸ”¹ Chunk {i + 1}")
            print(f"   â”œ Tokens: {len(tokens)}")
            print(f"   â”” Characters: {len(chunk)}")
            #print(f"   ðŸ“„ Content: {chunk[:100].replace(, ' ')}...\n")

    return chunks

from transformers import AutoTokenizer
from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)

from transformers import AutoTokenizer
from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)

from transformers import AutoTokenizer
from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)


import re
from transformers import AutoTokenizer
from langchain.text_splitter import (
    TokenTextSplitter,
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter
)


def read_pdf_and_split_by_headers(
    pdf_path: str,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    max_tokens: int = 400,
    overlap_tokens: int = 50,
    verbose: bool = False,
    header_lines: int = 1,
    footer_lines: int = 1,
) -> List[str]:
    all_pages_lines = []
    header_candidates = []
    footer_candidates = []
    possible_page_numbers = []

    # Step 1: Extract text from each page
    for page_layout in extract_pages(pdf_path):
        page_lines = []
        for element in page_layout:
            if isinstance(element, LTTextContainer):
                try:
                    for text_line in element:
                        if any(isinstance(char, LTChar) for char in text_line):
                            line_text = text_line.get_text().strip()
                            if line_text:
                                page_lines.append(line_text)
                except Exception as e:
                    print(f"Error reading line: {e}")
        if not page_lines:
            continue

        # Track headers, footers, and page numbers
        header_candidates.extend(page_lines[:header_lines])
        footer_candidates.extend(page_lines[-footer_lines:])
        if len(page_lines) >= 1:
            possible_page_numbers.append(page_lines[-1])  # Assume last line is page number (typical)

        all_pages_lines.append(page_lines)

    # Step 2: Identify repeating headers, footers, and page numbers
    def get_repeating_lines(lines, min_repeats=2):
        return [line for line, count in Counter(lines).items() if count >= min_repeats]

    repeated_headers = get_repeating_lines(header_candidates)
    repeated_footers = get_repeating_lines(footer_candidates)
    repeated_page_numbers = get_repeating_lines(possible_page_numbers)

    # Step 3: Filter all repeating noise
    combined_text = ""
    for page_lines in all_pages_lines:
        filtered_lines = [
            line for line in page_lines
            if line not in repeated_headers
            and line not in repeated_footers
            and line not in repeated_page_numbers
            and not re.match(r'^\s*(Page\s+\d+|\d+\s+of\s+\d+|\d+)\s*$', line)  # Pattern match for page numbers
        ]
        combined_text += "\n".join(filtered_lines) + "\n"

    # Step 4: Normalize headers
    lines = combined_text.splitlines()
    normalized_text = ""
    for line in lines:
        if re.match(r'^\s*#+\s*', line):
            normalized_text += "\n" + line.strip() + "\n"
        elif re.match(r'^\s*[A-Z][A-Za-z0-9\s\-:]{0,50}$', line) and len(line.strip().split()) <= 5:
            normalized_text += "\n# " + line.strip() + "\n"
        else:
            normalized_text += line + "\n"

    # Step 5: Split by Markdown-style headers
    raw_chunks = re.split(r'(?=\n# )', normalized_text.strip())

    # Step 6: Token-based chunking
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_tokens,
        chunk_overlap=overlap_tokens
    )

    final_chunks = []
    for raw in raw_chunks:
        lines = raw.strip().split('\n')
        if not lines:
            continue
        header = lines[0].strip()
        content = '\n'.join(lines[1:]).strip()
        if not content:
            continue
        small_chunks = splitter.split_text(content)
        for chunk in small_chunks:
            final_chunks.append(f"{header} {chunk}")

    # Step 7: Verbose output
    if verbose:
        print(f"\n📄 Total chunks created: {len(final_chunks)}")
        for i, c in enumerate(final_chunks):
            token_count = len(tokenizer.encode(c, add_special_tokens=False))
            print(f"\n🔹 Chunk {i+1}: {token_count} tokens | {len(c)} characters")
            print(c[:100].replace('\n', ' ') + "...")

    return final_chunks


def read_pdf_and_split_by_headers_old(
    pdf_path: str,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    max_tokens: int = 400,
    overlap_tokens: int = 50,
    verbose: bool = False
):
    text = ""

    # Step 1: Extract text (ignore images)
    for page_layout in extract_pages(pdf_path):
        for element in page_layout:
            if isinstance(element, LTTextContainer):
                try:
                    for text_line in element:
                        if any(isinstance(char, LTChar) for char in text_line):
                            line_text = text_line.get_text().strip()
                            if line_text:
                                text += line_text + "\n"
                except Exception as e:
                    print(f"Error reading line: {e}")

    # Step 2: Normalize headers to Markdown style
    lines = text.splitlines()
    normalized_text = ""
    for line in lines:
        if re.match(r'^\s*#+\s*', line):
            normalized_text += "\n" + line.strip() + "\n"
        elif re.match(r'^\s*[A-Z][A-Za-z0-9\s\-:]{0,50}$', line) and len(line.strip().split()) <= 5:
            # Treat uppercase short lines as headers
            normalized_text += "\n# " + line.strip() + "\n"
        else:
            normalized_text += line + "\n"

    # Step 3: Split text into header sections
    raw_chunks = re.split(r'(?=\n# )', normalized_text.strip())

    # Step 4: Chunk each section further by token count
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_tokens,
        chunk_overlap=overlap_tokens
    )

    final_chunks = []
    for raw in raw_chunks:
        lines = raw.strip().split('\n')
        if not lines:
            continue
        header = lines[0].strip()
        content = '\n'.join(lines[1:]).strip()
        if not content:
            continue

        small_chunks = splitter.split_text(content)
        for chunk in small_chunks:
            final_chunks.append(f"{header} {chunk}")

    # Step 5: Optionally show stats
    if verbose:
        print(f"\n📄 Total chunks created: {len(final_chunks)}")
        for i, c in enumerate(final_chunks):
            token_count = len(tokenizer.encode(c, add_special_tokens=False))
            print(f"\n🔹 Chunk {i+1}: {token_count} tokens | {len(c)} characters")
            print(c[:100].replace('\n', ' ') + "...")

    return final_chunks


def preprocess_markdown_headers_old(text: str) -> List[Tuple[str, str]]:
    """
    Returns a list of (line, current_header) pairs.
    Each line is paired with the most recent preceding header.
    """
    lines = text.splitlines()
    current_header = ""
    result = []

    for line in lines:
        stripped = line.strip()

        # If line is a header, update current_header
        if re.match(r"^#{1,6} ", stripped):
            current_header = stripped

        result.append((line, current_header))

    return result

def preprocess_markdown_headers(text: str) -> str:
    """
    Ensures that all markdown headers are followed by at least one blank line.
    This avoids header skipping when there is no content under a subheader.
    """
    lines = text.splitlines()
    fixed_lines = []
    for i, line in enumerate(lines):
        fixed_lines.append(line)
        if re.match(r"^#+ ", line.strip()):
            # Check if next line is another header (and not content)
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                if re.match(r"^#+ ", next_line):
                    # Insert placeholder content to preserve this header
                    fixed_lines.append("_placeholder_")
    return "\n".join(fixed_lines)


#========================== Star New Code Chunk with Capital letter==================
#==================================================================================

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

def generate_heading_tags(text, top_n=3):
    """
    Extract headers from the text and reuse generate_tags() to get semantic tags.
    """
    # Extract all lines that are headers: # Header # or ## Subheader ##
    headers = re.findall(r'#+\s*(.*?)\s*#+', text)
    header_text = ' '.join(headers).strip()

    if not header_text:
        return ""

    # Reuse your existing generate_tags function
    return generate_tags(header_text, top_n=top_n)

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

def chunk_text_with_langchain_advance(raw_text, target_chunk_size=400):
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


def generate_tag_list(text, top_n=5):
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
            unique_keywords.append(normalize_text(kw))
        if len(unique_keywords) >= top_n:
            break

    return unique_keywords

def generate_a_tag(text, top_n=1):
    """
    Generate one semantic tag using KeyBERT from the full text.
    Deduplicate similar keywords.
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
        normalized_kw = normalize_text(kw)
        if not any(is_similar(normalized_kw, existing_kw) for existing_kw in unique_keywords):
            unique_keywords.append(normalized_kw)
        if len(unique_keywords) >= top_n:
            break

    return unique_keywords[:1]  # Return only the top 1 tag

#==========================End New Code Chunk with Capital letter==================
#==================================================================================


def chunk_text_with_langchain_advance_old_27_06(
    text,
    method: str = "markdown",  # Options: "token", "recursive", "markdown"
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    max_tokens: int = 400,
    overlap_tokens: int = 50,
    verbose: bool = False
):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    chunks = []

    if verbose:
        print(f"\n📘 Chunking with method: '{method}' | Model: {model_name}")
        print(f"Max tokens: {max_tokens} | Overlap tokens: {overlap_tokens}")

    if method == "token":
        splitter = TokenTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "recursive":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "markdown":
        # 🧽 Fix: Preprocess headers to avoid skipping empty ones
        text = preprocess_markdown_headers(text)

        header_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[
            ("#", "Header 1"),
            ("##", "Header 2"),
            ("###", "Header 3")
        ])
        docs = header_splitter.split_text(text)

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens
        )

        current_header_1 = ""
        current_header_2 = ""
        current_header_3 = ""

        for doc in docs:
            metadata = doc.metadata

            # Update current headers based on what's in this doc
            if "Header 1" in metadata:
                current_header_1 = metadata["Header 1"]
            if "Header 2" in metadata:
                current_header_2 = metadata["Header 2"]
            if "Header 3" in metadata:
                current_header_3 = metadata["Header 3"]

            # Build the base header context
            base_header = ""
            if current_header_1:
                base_header += f"# {current_header_1}#\n"
            if current_header_2:
                base_header += f"## {current_header_2}##\n"
            if current_header_3:
                base_header += f"## {current_header_3}###\n"

            content = doc.page_content.replace("_placeholder_", "").strip()
            if not content:
                continue

            small_chunks = splitter.split_text(content)
            for i, chunk in enumerate(small_chunks):
                full_chunk = f"{base_header}{chunk}"
                chunks.append(full_chunk)

    else:
        raise ValueError(f"Unsupported method '{method}'. Use 'token', 'recursive', or 'markdown'.")

    if verbose:
        print(f"\n📚 Total Chunks: {len(chunks)}\n" + "-" * 60)
        for i, chunk in enumerate(chunks):
            tokens = tokenizer.encode(chunk, add_special_tokens=False)
            #tokens= num_tokens_gpt(chunk)
            print(f"🔹 Chunk {i + 1}")
            print(f"   ├ Tokens: ({len(tokens)}")
            print(f"   └ Characters: {len(chunk)}")
            #print(f"   📄 Content: {chunk[:100].replace('\n', ' ')}...\n")

    return chunks



def chunk_text_with_langchain_advance_old(
    text,
    method: str = "markdown",  # Options: "token", "recursive", "markdown"
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    max_tokens: int = 512,
    overlap_tokens: int = 50,
    verbose: bool = False
):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    chunks = []

    if verbose:
        print(f"\n📘 Chunking with method: '{method}' | Model: {model_name}")
        print(f"Max tokens: {max_tokens} | Overlap tokens: {overlap_tokens}")

    if method == "token":
        splitter = TokenTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "recursive":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens,
        )
        chunks = splitter.split_text(text)

    elif method == "markdown":
        header_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[
            ("#", "Header 1"),
            ("##", "Header 2")
        ])
        docs = header_splitter.split_text(text)

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=max_tokens,
            chunk_overlap=overlap_tokens
        )

        current_header_1 = ""
        current_header_2 = ""

        for doc in docs:
            metadata = doc.metadata

            # Update current headers based on what's in this doc
            if "Header 1" in metadata:
                current_header_1 = metadata["Header 1"]
            if "Header 2" in metadata:
                current_header_2 = metadata["Header 2"]

            # Build the base header context
            base_header = ""
            if current_header_1:
                base_header += f"# {current_header_1}\n"
            if current_header_2:
                base_header += f"## {current_header_2}\n"

            # Split this doc's content into token-limited chunks
            small_chunks = splitter.split_text(doc.page_content)

            for i, chunk in enumerate(small_chunks):
                # Always prepend headers (until a new header updates them)
                full_chunk = f"{base_header}{chunk}"
                chunks.append(full_chunk)

    else:
        raise ValueError(f"Unsupported method '{method}'. Use 'token', 'recursive', or 'markdown'.")

    if verbose:
        print(f"\n📚 Total Chunks: {len(chunks)}\n" + "-" * 60)
        for i, chunk in enumerate(chunks):
            tokens = tokenizer.encode(chunk, add_special_tokens=False)
            print(f"🔹 Chunk {i + 1}")
            print(f"   ├ Tokens: {len(tokens)}")
            print(f"   └ Characters: {len(chunk)}")
            #print(f"   📄 Content: {chunk[:100].replace('\n', ' ')}...\n")

    return chunks





from langchain.text_splitter import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langchain.schema import Document

from langchain.text_splitter import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langchain.schema import Document

def split_markdown_with_headers_and_overlap(
    markdown_text: str,
    chunk_size: int = 450,
    chunk_overlap: int = 50,
):
    """
    Split markdown text by headers, further split into overlapping chunks,
    and preserve headers in each chunk's content.

    Args:
        markdown_text (str): Markdown text to split.
        chunk_size (int): Size of each chunk.
        chunk_overlap (int): Overlap between chunks.

    Returns:
        List[Document]: List of chunks, each with headers included.
    """
    # Step 1: Split by markdown headers
    md_splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[
        ("#", "Header1"),
        ("##", "Header2"),
        ("###", "Header3"),
    ])
    header_docs = md_splitter.split_text(markdown_text)

    # Step 2: Further split each document with overlap
    recursive_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    final_chunks = []
    for doc in header_docs:
        # Rebuild header path from metadata
        headers = []
        for key in ["Header1", "Header2", "Header3"]:
            if key in doc.metadata:
                level = key.count("Header") + 1
                headers.append(f"{'#' * level} {doc.metadata[key]}")
        header_text = "\n".join(headers).strip()

        # Combine headers with content
        full_text = f"{header_text}\n\n{doc.page_content}".strip()

        # Make a new document with combined content + metadata
        combined_doc = Document(page_content=full_text, metadata=doc.metadata)

        # Split with overlap
        chunks = recursive_splitter.split_documents([combined_doc])
        final_chunks.extend(chunks)

    return final_chunks



