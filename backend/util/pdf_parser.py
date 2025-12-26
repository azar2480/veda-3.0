"""
Robust PDF Parser with Multiple Fallbacks
PyMuPDF → PyPDF2 → OCR fallback with text normalization
"""

import os
import re
import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass


# Robust PyMuPDF (fitz) import: try standard import first, fallback to custom loader
FITZ_AVAILABLE = False
fitz = None
try:
    import fitz  # PyMuPDF standard import
    FITZ_AVAILABLE = True
    logging.info("PyMuPDF imported successfully via standard import")
except ImportError:
    try:
        import importlib.util
        import sys
        # Find the PyMuPDF package in site-packages
        for path in sys.path:
            if 'site-packages' in path:
                fitz_path = os.path.join(path, 'fitz', '__init__.py')
                if os.path.exists(fitz_path):
                    spec = importlib.util.spec_from_file_location("fitz", fitz_path)
                    if spec and spec.loader:
                        fitz = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(fitz)
                        FITZ_AVAILABLE = True
                        logging.info("PyMuPDF imported successfully via direct path")
                        break
        if not FITZ_AVAILABLE:
            raise ImportError("Could not find PyMuPDF in site-packages")
    except (ImportError, AttributeError, OSError) as e:
        logging.warning(f"PyMuPDF not available: {e}")
        FITZ_AVAILABLE = False
        fitz = None

from PyPDF2 import PdfReader
import pytesseract
from PIL import Image
import io
import tempfile
import hashlib

# Add DOCX support
try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    logging.warning("python-docx not available, DOCX parsing disabled")

logger = logging.getLogger(__name__)

@dataclass
class PDFPage:
    """Represents a parsed PDF page with metadata"""
    page_number: int
    text: str
    filename: str
    sha256: str
    word_count: int
    char_count: int

@dataclass
class PDFDocument:
    """Represents a fully parsed PDF document"""
    filename: str
    pages: List[PDFPage]
    total_pages: int
    total_words: int
    total_chars: int
    sha256: str

class RobustPDFParser:
    """Robust PDF parser with multiple fallback strategies"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def parse_pdf(self, file_path: str, filename: str) -> PDFDocument:
        """
        Parse PDF with multiple fallback strategies:
        1. PyMuPDF (fastest, best quality)
        2. PyPDF2 (fallback)
        3. OCR (last resort for scanned PDFs)
        """
        self.logger.info(f"Starting PDF parsing for {filename}")

        # Validate file path
        if not file_path or not os.path.exists(file_path):
            raise ValueError(f"File not found: {file_path}")

        # Check file size
        try:
            file_size = os.path.getsize(file_path)
            if file_size == 0:
                raise ValueError(f"Empty file: {filename}")
            if file_size > 100 * 1024 * 1024:  # 100MB
                raise ValueError(f"File too large: {file_size} bytes (max 100MB)")
        except OSError as e:
            raise ValueError(f"Cannot access file {filename}: {str(e)}")

        # Check file extension
        if not filename.lower().endswith('.pdf'):
            raise ValueError(f"Not a PDF file: {filename}")

        # Calculate document SHA256
        try:
            doc_sha = self._calculate_file_sha256(file_path)
        except Exception as e:
            raise ValueError(f"Cannot calculate file hash for {filename}: {str(e)}")

        # Try PyMuPDF first (best quality)
        try:
            self.logger.info("Attempting PyMuPDF parsing...")
            pages = self._parse_with_pymupdf(file_path, filename)
            if pages and any(page.text.strip() for page in pages):
                self.logger.info(f"PyMuPDF parsing successful: {len(pages)} pages")
                return self._create_document(filename, pages, doc_sha)
        except ImportError:
            self.logger.warning("PyMuPDF not available, trying PyPDF2")
        except Exception as e:
            self.logger.warning(f"PyMuPDF parsing failed: {e}")

        # Fallback to PyPDF2
        try:
            self.logger.info("Attempting PyPDF2 parsing...")
            pages = self._parse_with_pypdf2(file_path, filename)
            if pages and any(page.text.strip() for page in pages):
                self.logger.info(f"PyPDF2 parsing successful: {len(pages)} pages")
                return self._create_document(filename, pages, doc_sha)
        except ImportError:
            self.logger.warning("PyPDF2 not available, trying OCR")
        except Exception as e:
            self.logger.warning(f"PyPDF2 parsing failed: {e}")

        # Last resort: OCR
        try:
            self.logger.info("Attempting OCR parsing...")
            pages = self._parse_with_ocr(file_path, filename)
            if pages and any(page.text.strip() for page in pages):
                self.logger.info(f"OCR parsing successful: {len(pages)} pages")
                return self._create_document(filename, pages, doc_sha)
        except ImportError:
            self.logger.error("OCR libraries not available (PIL, pytesseract)")
        except Exception as e:
            self.logger.error(f"OCR parsing failed: {e}")

        # If all methods fail, return empty document with error info
        self.logger.error(f"All parsing methods failed for {filename}")
        raise ValueError(f"Unable to extract text from {filename}. The file may be corrupted, password-protected, or contain only images without OCR capability.")

    def _parse_with_pymupdf(self, file_path: str, filename: str) -> List[PDFPage]:
        """Parse PDF using PyMuPDF (fitz) with improved error handling"""
        if not FITZ_AVAILABLE or fitz is None:
            self.logger.warning("PyMuPDF not available, skipping PyMuPDF parsing")
            return []
            
        pages = []

        try:
            with fitz.open(file_path) as doc:
                if len(doc) == 0:
                    self.logger.warning(f"PDF {filename} has no pages")
                    return []

                for page_num in range(len(doc)):
                    try:
                        page = doc.load_page(page_num)

                        # Extract text with layout preservation
                        text = page.get_text()

                        # Skip empty pages
                        if not text or not text.strip():
                            self.logger.debug(f"Skipping empty page {page_num + 1} in {filename}")
                            continue

                        # Normalize text
                        text = self._normalize_text(text)

                        # Skip pages with too little content
                        if len(text.strip()) < 10:
                            self.logger.debug(f"Skipping page {page_num + 1} with insufficient content")
                            continue

                        # Create page object
                        page_obj = PDFPage(
                            page_number=page_num + 1,
                            text=text,
                            filename=filename,
                            sha256=self._calculate_text_sha256(text),
                            word_count=len(text.split()),
                            char_count=len(text)
                        )
                        pages.append(page_obj)

                    except Exception as e:
                        self.logger.error(f"Failed to parse page {page_num + 1} in {filename}: {e}")
                        continue

        except Exception as e:
            self.logger.error(f"PyMuPDF parsing failed for {filename}: {e}")
            raise

        if not pages:
            self.logger.warning(f"No valid pages found in {filename} using PyMuPDF")
            return []

        self.logger.info(f"PyMuPDF extracted {len(pages)} valid pages from {filename}")
        return pages

    def _parse_with_pypdf2(self, file_path: str, filename: str) -> List[PDFPage]:
        """Parse PDF using PyPDF2 with improved error handling"""
        pages = []

        try:
            with open(file_path, 'rb') as file:
                pdf = PdfReader(file)

                if len(pdf.pages) == 0:
                    self.logger.warning(f"PDF {filename} has no pages")
                    return []

                for page_num in range(len(pdf.pages)):
                    try:
                        page = pdf.pages[page_num]

                        # Extract text
                        text = page.extract_text()

                        # Skip empty pages
                        if not text or not text.strip():
                            self.logger.debug(f"Skipping empty page {page_num + 1} in {filename}")
                            continue

                        # Normalize text
                        text = self._normalize_text(text)

                        # Skip pages with too little content
                        if len(text.strip()) < 10:
                            self.logger.debug(f"Skipping page {page_num + 1} with insufficient content")
                            continue

                        # Create page object
                        page_obj = PDFPage(
                            page_number=page_num + 1,
                            text=text,
                            filename=filename,
                            sha256=self._calculate_text_sha256(text),
                            word_count=len(text.split()),
                            char_count=len(text)
                        )
                        pages.append(page_obj)

                    except Exception as e:
                        self.logger.error(f"Failed to parse page {page_num + 1} in {filename}: {e}")
                        continue

        except Exception as e:
            self.logger.error(f"PyPDF2 parsing failed for {filename}: {e}")
            raise

        if not pages:
            self.logger.warning(f"No valid pages found in {filename} using PyPDF2")
            return []

        self.logger.info(f"PyPDF2 extracted {len(pages)} valid pages from {filename}")
        return pages

    def _parse_with_ocr(self, file_path: str, filename: str) -> List[PDFPage]:
        """Parse PDF using OCR for scanned documents with improved error handling"""
        if not FITZ_AVAILABLE or fitz is None:
            self.logger.warning("PyMuPDF not available, skipping OCR parsing")
            return []
            
        pages = []

        try:
            with fitz.open(file_path) as doc:
                if len(doc) == 0:
                    self.logger.warning(f"PDF {filename} has no pages")
                    return []

                for page_num in range(len(doc)):
                    try:
                        page = doc.load_page(page_num)

                        # Convert page to image with higher quality
                        pix = page.get_pixmap(matrix=fitz.Matrix(3, 3))  # 3x scaling for better OCR
                        img_data = pix.tobytes("png")

                        # Convert to PIL Image
                        img = Image.open(io.BytesIO(img_data))

                        # Perform OCR with error handling
                        try:
                            text = pytesseract.image_to_string(img, lang='eng')
                        except Exception as ocr_error:
                            self.logger.warning(f"OCR failed for page {page_num + 1} in {filename}: {ocr_error}")
                            text = ""

                        # Skip empty pages
                        if not text or not text.strip():
                            self.logger.debug(f"OCR produced no text for page {page_num + 1} in {filename}")
                            continue

                        # Normalize text
                        text = self._normalize_text(text)

                        # Skip pages with too little content
                        if len(text.strip()) < 5:  # OCR might produce very little text
                            self.logger.debug(f"Skipping page {page_num + 1} with insufficient OCR content")
                            continue

                        # Create page object
                        page_obj = PDFPage(
                            page_number=page_num + 1,
                            text=text,
                            filename=filename,
                            sha256=self._calculate_text_sha256(text),
                            word_count=len(text.split()),
                            char_count=len(text)
                        )
                        pages.append(page_obj)

                    except Exception as e:
                        self.logger.error(f"Failed to OCR page {page_num + 1} in {filename}: {e}")
                        continue

        except Exception as e:
            self.logger.error(f"OCR parsing failed for {filename}: {e}")
            raise

        if not pages:
            self.logger.warning(f"No valid pages found in {filename} using OCR")
            return []

        self.logger.info(f"OCR extracted {len(pages)} valid pages from {filename}")
        return pages

    def _normalize_text(self, text: str) -> str:
        """Normalize extracted text for consistency with improved handling"""
        if not text:
            return ""

        # Remove excessive whitespace and normalize line breaks
        text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)

        # Normalize line breaks
        text = re.sub(r'\n+', '\n', text)

        # Remove trailing/leading whitespace from each line
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        text = '\n'.join(lines)

        # Remove excessive spaces
        text = re.sub(r' +', ' ', text)

        # Remove control characters except newlines and tabs
        text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', text)

        # Fix common OCR issues
        text = re.sub(r'([a-z])\s+([A-Z])', r'\1 \2', text)  # Fix word spacing
        text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)  # Fix missing spaces between words

        # Remove isolated punctuation at line starts/ends
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line and not re.match(r'^[^\w\s]*$', line):  # Skip lines that are only punctuation
                cleaned_lines.append(line)

        text = '\n'.join(cleaned_lines)

        return text.strip()

    def _calculate_file_sha256(self, file_path: str) -> str:
        """Calculate SHA256 hash of file"""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _calculate_text_sha256(self, text: str) -> str:
        """Calculate SHA256 hash of text"""
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _create_document(self, filename: str, pages: List[PDFPage], doc_sha: str) -> PDFDocument:
        """Create PDFDocument from parsed pages"""
        total_words = sum(page.word_count for page in pages)
        total_chars = sum(page.char_count for page in pages)

        return PDFDocument(
            filename=filename,
            pages=pages,
            total_pages=len(pages),
            total_words=total_words,
            total_chars=total_chars,
            sha256=doc_sha
        )

class DocParser:
    """Parser for DOC and DOCX files"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def parse_doc(self, file_path: str, filename: str) -> PDFDocument:
        """
        Parse DOC or DOCX file
        """
        self.logger.info(f"Starting DOC parsing for {filename}")

        # Validate file path
        if not file_path or not os.path.exists(file_path):
            raise ValueError(f"File not found: {file_path}")

        # Check file size
        try:
            file_size = os.path.getsize(file_path)
            if file_size == 0:
                raise ValueError(f"Empty file: {filename}")
            if file_size > 100 * 1024 * 1024:  # 100MB
                raise ValueError(f"File too large: {file_size} bytes (max 100MB)")
        except OSError as e:
            raise ValueError(f"Cannot access file {filename}: {str(e)}")

        file_ext = filename.lower().split('.')[-1]
        if file_ext not in ['doc', 'docx']:
            raise ValueError(f"Not a DOC/DOCX file: {filename}")

        # Calculate document SHA256
        try:
            doc_sha = self._calculate_file_sha256(file_path)
        except Exception as e:
            raise ValueError(f"Cannot calculate file hash for {filename}: {str(e)}")

        if file_ext == 'docx':
            return self._parse_docx(file_path, filename, doc_sha)
        elif file_ext == 'doc':
            raise ValueError(f"DOC files are not yet supported: {filename}")

    def _parse_docx(self, file_path: str, filename: str, doc_sha: str) -> PDFDocument:
        """Parse DOCX using python-docx"""
        if not DOCX_AVAILABLE:
            raise ImportError("python-docx not available for DOCX parsing")

        pages = []
        try:
            doc = Document(file_path)
            text = ""
            for para in doc.paragraphs:
                text += para.text + "\n"

            # Normalize text
            text = self._normalize_text(text)

            # For DOCX, treat as single page
            if text.strip():
                page_obj = PDFPage(
                    page_number=1,
                    text=text,
                    filename=filename,
                    sha256=self._calculate_text_sha256(text),
                    word_count=len(text.split()),
                    char_count=len(text)
                )
                pages.append(page_obj)

        except Exception as e:
            self.logger.error(f"DOCX parsing failed for {filename}: {e}")
            raise

        if not pages:
            raise ValueError(f"No text extracted from DOCX {filename}")

        return self._create_document(filename, pages, doc_sha)

    def _normalize_text(self, text: str) -> str:
        """Normalize extracted text"""
        if not text:
            return ""

        # Remove excessive whitespace
        text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)
        text = re.sub(r'\n+', '\n', text)
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        text = '\n'.join(lines)
        text = re.sub(r' +', ' ', text)
        text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]', '', text)
        return text.strip()

    def _calculate_file_sha256(self, file_path: str) -> str:
        """Calculate SHA256 hash of file"""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def _calculate_text_sha256(self, text: str) -> str:
        """Calculate SHA256 hash of text"""
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _create_document(self, filename: str, pages: List[PDFPage], doc_sha: str) -> PDFDocument:
        """Create PDFDocument from parsed pages"""
        total_words = sum(page.word_count for page in pages)
        total_chars = sum(page.char_count for page in pages)

        return PDFDocument(
            filename=filename,
            pages=pages,
            total_pages=len(pages),
            total_words=total_words,
            total_chars=total_chars,
            sha256=doc_sha
        )

# Global parser instances
pdf_parser = RobustPDFParser()
doc_parser = DocParser()
