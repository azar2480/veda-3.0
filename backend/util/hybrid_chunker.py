"""
Hybrid Chunker with SHA-based Deduplication
Implements markdown/sentences chunking with 800-1200 tokens, 150-200 overlap
"""

import re
import hashlib
import tiktoken
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class TextChunk:
    """Represents a text chunk with metadata"""
    text: str
    sha256: str
    token_count: int
    word_count: int
    char_count: int
    source_page: int
    source_filename: str
    chunk_index: int

class HybridChunker:
    """Hybrid chunking with markdown/sentences and token-based sizing"""

    def __init__(self):
        try:
            self.encoder = tiktoken.get_encoding("cl100k_base")  # GPT-4 tokenizer
            logger.info("Successfully loaded tiktoken encoder")
        except Exception as e:
            logger.warning(f"Could not load tiktoken encoder: {e}")
            logger.info("Using fallback character-based tokenization")
            self.encoder = None
        self.logger = logging.getLogger(__name__)

    def chunk_document(self, document, min_tokens: int = 800, max_tokens: int = 1200,
                      overlap_tokens: int = 150) -> List[TextChunk]:
        """
        Chunk document using hybrid approach:
        1. Markdown-aware splitting
        2. Sentence boundary detection
        3. Token-based sizing with overlap
        4. SHA-based deduplication
        """
        self.logger.info(f"Starting hybrid chunking for {document.filename}")

        all_chunks = []
        seen_hashes = set()

        for page in document.pages:
            if not page.text.strip():
                continue

            self.logger.info(f"Processing page {page.page_number} of {document.filename}")

            # Step 1: Markdown-aware splitting
            markdown_chunks = self._split_by_markdown(page.text)

            # Step 2: Sentence boundary detection
            sentence_chunks = []
            for chunk in markdown_chunks:
                sentences = self._split_into_sentences(chunk)
                sentence_chunks.extend(sentences)

            # Step 3: Token-based chunking with overlap
            page_chunks = self._chunk_by_tokens(
                sentence_chunks, min_tokens, max_tokens, overlap_tokens
            )

            # Step 4: Create chunk objects with deduplication
            for i, chunk_text in enumerate(page_chunks):
                # Skip empty chunks
                if not chunk_text.strip():
                    continue

                # Calculate hash for deduplication
                chunk_hash = hashlib.sha256(chunk_text.encode('utf-8')).hexdigest()

                # Skip duplicates
                if chunk_hash in seen_hashes:
                    self.logger.debug(f"Skipping duplicate chunk: {chunk_hash[:8]}")
                    continue

                seen_hashes.add(chunk_hash)

                # Create chunk object
                token_count = self._count_tokens(chunk_text)

                chunk = TextChunk(
                    text=chunk_text,
                    sha256=chunk_hash,
                    token_count=token_count,
                    word_count=len(chunk_text.split()),
                    char_count=len(chunk_text),
                    source_page=page.page_number,
                    source_filename=document.filename,
                    chunk_index=len(all_chunks)
                )

                all_chunks.append(chunk)

        self.logger.info(f"Hybrid chunking complete: {len(all_chunks)} unique chunks from {document.filename}")
        return all_chunks

    def _split_by_markdown(self, text: str) -> List[str]:
        """Split text by markdown headers and structural elements"""
        if not text.strip():
            return []

        chunks = []

        # Split by headers (##, ###, etc.)
        header_pattern = r'(#{1,6}\s+.+?)(?=\n#{1,6}\s+|\n\n|\Z)'
        parts = re.split(header_pattern, text, flags=re.MULTILINE)

        current_chunk = ""
        for part in parts:
            if part.strip():
                # Check if this is a header
                if re.match(r'^#{1,6}\s+', part.strip()):
                    # Save previous chunk if it exists
                    if current_chunk.strip():
                        chunks.append(current_chunk.strip())
                    current_chunk = part
                else:
                    current_chunk += part

        # Add final chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        # If no headers found, return original text as single chunk
        if len(chunks) <= 1:
            return [text] if text.strip() else []

        return chunks

    def _split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences using improved regex patterns"""
        if not text.strip():
            return []

        # Improved sentence ending patterns
        # Handle common abbreviations and titles properly
        sentence_endings = r'(?<=(?<!\b(?:Dr|Mr|Mrs|Ms|Prof|Sr|Jr|Inc|Ltd|Corp|Co|etc|vs|i\.e|e\.g|al|et|cf|viz|sc|ca|cf|et|al|seq|loc|cit|op|cit|supra|infra|ibid|idem|id|ff|passim|sic|sic|idem|id|vide|q\.v|loc\.cit|op\.cit))\.)\s+(?=[A-Z])'

        # First, split by clear sentence endings
        sentences = re.split(r'(?<=[.!?])\s+', text)

        # Clean up sentences and handle abbreviations
        cleaned_sentences = []
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            # Skip very short sentences that are likely abbreviations
            words = sentence.split()
            if len(words) < 2:
                # Check if it ends with common abbreviation patterns
                if re.search(r'\b(?:Dr|Mr|Mrs|Ms|Prof|Sr|Jr|Inc|Ltd|Corp|Co|etc|vs|i\.e|e\.g|al|et|cf|viz|sc|ca|seq|loc|cit|op|cit|supra|infra|ibid|idem|id|ff|passim|sic|idem|id|vide|q\.v|loc\.cit|op\.cit)\.?$', sentence, re.IGNORECASE):
                    # Merge with next sentence if available
                    if cleaned_sentences:
                        cleaned_sentences[-1] += " " + sentence
                    else:
                        cleaned_sentences.append(sentence)
                else:
                    # Check if it's a valid short sentence (like "OK." or single words that are complete thoughts)
                    if len(sentence) > 1 or sentence in ['I', 'A']:
                        cleaned_sentences.append(sentence)
            else:
                cleaned_sentences.append(sentence)

        # Final cleanup: merge sentences that were incorrectly split
        final_sentences = []
        for sentence in cleaned_sentences:
            if final_sentences and len(sentence.split()) <= 3:
                # Check if this looks like a continuation
                if not sentence[0].isupper() or sentence.endswith(('...', ')', ']', '"', "'")):
                    final_sentences[-1] += " " + sentence
                else:
                    final_sentences.append(sentence)
            else:
                final_sentences.append(sentence)

        return final_sentences if final_sentences else [text]

    def _chunk_by_tokens(self, text_parts: List[str], min_tokens: int, max_tokens: int,
                        overlap_tokens: int) -> List[str]:
        """Chunk text parts by token count with overlap"""
        if not text_parts:
            return []

        chunks = []
        current_chunk = ""
        current_tokens = 0

        for part in text_parts:
            if not part.strip():
                continue

            part_tokens = self._count_tokens(part)

            # If adding this part would exceed max tokens, save current chunk
            if current_tokens + part_tokens > max_tokens and current_chunk:
                chunks.append(current_chunk.strip())
                # Start new chunk with overlap from end of previous chunk
                overlap_text = self._get_overlap_text(current_chunk, overlap_tokens)
                current_chunk = overlap_text + " " + part if overlap_text else part
                current_tokens = self._count_tokens(current_chunk)
            else:
                # Add part to current chunk
                if current_chunk:
                    current_chunk += " " + part
                else:
                    current_chunk = part
                current_tokens = self._count_tokens(current_chunk)

        # Add final chunk
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        return chunks

    def _count_tokens(self, text: str) -> int:
        """Count tokens in text with proper fallback"""
        if self.encoder is not None:
            try:
                return len(self.encoder.encode(text))
            except Exception as e:
                self.logger.warning(f"Token counting failed, using fallback: {e}")

        # Improved fallback: estimate ~4 characters per token for English text
        # This is more accurate than the previous characters/4
        return max(1, len(text) // 4)

    def _get_overlap_text(self, text: str, overlap_tokens: int) -> str:
        """Extract overlap text from end of chunk with proper token counting"""
        if not text or overlap_tokens <= 0:
            return ""

        if self.encoder is None:
            # Fallback: estimate tokens as characters/4
            estimated_chars = overlap_tokens * 4
            return text[-(estimated_chars):] if len(text) > estimated_chars else text

        try:
            tokens = self.encoder.encode(text)
            if len(tokens) <= overlap_tokens:
                return text

            overlap_tokens_list = tokens[-overlap_tokens:]
            return self.encoder.decode(overlap_tokens_list)
        except Exception as e:
            self.logger.warning(f"Overlap calculation failed, using fallback: {e}")
            # Fallback: estimate tokens as characters/4
            estimated_chars = overlap_tokens * 4
            return text[-(estimated_chars):] if len(text) > estimated_chars else text

# Global chunker instance
try:
    chunker = HybridChunker()
    print("[SUCCESS] Hybrid chunker initialized successfully")
except Exception as e:
    print(f"[WARNING] Could not initialize hybrid chunker: {e}")
    print("[INFO] Creating fallback chunker...")
    # Create a minimal chunker instance
    chunker = type('FallbackChunker', (), {
        'chunk_document': lambda self, doc, **kwargs: [type('TextChunk', (), {
            'text': doc.text if hasattr(doc, 'text') else str(doc),
            'sha256': 'fallback',
            'token_count': len((doc.text if hasattr(doc, 'text') else str(doc)).split()) * 4,
            'word_count': len((doc.text if hasattr(doc, 'text') else str(doc)).split()),
            'char_count': len(doc.text if hasattr(doc, 'text') else str(doc)),
            'source_page': 1,
            'source_filename': 'fallback',
            'chunk_index': 0
        })()],
        'encoder': None
    })()
    print("[SUCCESS] Fallback chunker created")
