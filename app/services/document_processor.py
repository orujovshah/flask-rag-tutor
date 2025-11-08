"""
Document processing service for text extraction and chunking.
Handles PDF, TXT, MD, and DOCX files.
"""
from pathlib import Path
from typing import List, Dict, Any
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

# Document parsers
try:
    import fitz  # PyMuPDF - much faster than pypdf
    USE_PYMUPDF = True
except ImportError:
    from pypdf import PdfReader
    USE_PYMUPDF = False
import docx


class DocumentProcessor:
    """Process documents: extract text, clean, and chunk"""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        """
        Initialize document processor.

        Args:
            chunk_size: Maximum characters per chunk
            chunk_overlap: Number of characters to overlap between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def extract_text(self, file_path: str, file_type: str) -> Dict[str, Any]:
        """
        Extract text from a document.

        Args:
            file_path: Path to the document file
            file_type: File extension (pdf, txt, md, docx)

        Returns:
            Dictionary with extracted text and metadata
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Route to appropriate extractor
        extractors = {
            'pdf': self._extract_pdf,
            'txt': self._extract_txt,
            'md': self._extract_markdown,
            'docx': self._extract_docx
        }

        extractor = extractors.get(file_type.lower())
        if not extractor:
            raise ValueError(f"Unsupported file type: {file_type}")

        return extractor(file_path)

    def _extract_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from PDF file (uses PyMuPDF if available for 5-10x speed)"""
        try:
            if USE_PYMUPDF:
                # PyMuPDF (fitz) - much faster, 5-10x speed improvement
                doc = fitz.open(str(file_path))
                total_pages = len(doc)
                text_parts = []

                print(f"     Extracting {total_pages} pages from PDF...")
                for page_num in range(total_pages):
                    if page_num > 0 and page_num % 5 == 0:
                        print(f"     Progress: {page_num}/{total_pages} pages extracted")
                    page = doc[page_num]
                    text = page.get_text()
                    if text.strip():
                        text_parts.append(text)

                doc.close()
                print(f"     ✓ Extracted all {total_pages} pages, joining text...")
                full_text = "\n\n".join(text_parts)
                print(f"     ✓ Text joined ({len(full_text)} chars total)")

                return {
                    'text': full_text,
                    'metadata': {
                        'total_pages': total_pages,
                        'file_type': 'pdf',
                        'extractor': 'pymupdf'
                    }
                }
            else:
                # Fallback to pypdf (slower)
                reader = PdfReader(str(file_path))
                total_pages = len(reader.pages)
                text_parts = []

                for page_num, page in enumerate(reader.pages, start=1):
                    text = page.extract_text()
                    if text.strip():
                        text_parts.append(text)

                full_text = "\n\n".join(text_parts)

                return {
                    'text': full_text,
                    'metadata': {
                        'total_pages': total_pages,
                        'file_type': 'pdf',
                        'extractor': 'pypdf'
                    }
                }
        except Exception as e:
            raise Exception(f"Error extracting PDF: {str(e)}")

    def _extract_txt(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from TXT file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

            return {
                'text': text,
                'metadata': {
                    'char_count': len(text),
                    'file_type': 'txt'
                }
            }
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, 'r', encoding='latin-1') as f:
                text = f.read()

            return {
                'text': text,
                'metadata': {
                    'char_count': len(text),
                    'file_type': 'txt',
                    'encoding': 'latin-1'
                }
            }

    def _extract_markdown(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from Markdown file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                md_text = f.read()

            # Remove markdown syntax directly (faster than HTML conversion)
            text = md_text

            # Remove code blocks
            text = re.sub(r'```[\s\S]*?```', '', text)
            text = re.sub(r'`[^`]+`', '', text)

            # Remove links but keep text: [text](url) -> text
            text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)

            # Remove images: ![alt](url)
            text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', '', text)

            # Remove bold/italic markers: **text** or *text* -> text
            text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
            text = re.sub(r'\*([^\*]+)\*', r'\1', text)
            text = re.sub(r'__([^_]+)__', r'\1', text)
            text = re.sub(r'_([^_]+)_', r'\1', text)

            # Remove headers: ### Header -> Header
            text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)

            # Remove horizontal rules
            text = re.sub(r'^[\-\*]{3,}$', '', text, flags=re.MULTILINE)

            return {
                'text': text,
                'metadata': {
                    'char_count': len(text),
                    'file_type': 'md',
                    'original_markdown': md_text[:500]  # Store snippet
                }
            }
        except Exception as e:
            raise Exception(f"Error extracting Markdown: {str(e)}")

    def _extract_docx(self, file_path: Path) -> Dict[str, Any]:
        """Extract text from DOCX file"""
        try:
            doc = docx.Document(str(file_path))
            paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
            text = "\n\n".join(paragraphs)

            return {
                'text': text,
                'metadata': {
                    'paragraph_count': len(paragraphs),
                    'char_count': len(text),
                    'file_type': 'docx'
                }
            }
        except Exception as e:
            raise Exception(f"Error extracting DOCX: {str(e)}")

    def clean_text(self, text: str) -> str:
        """
        Clean and normalize text (optimized version).

        Args:
            text: Raw text to clean

        Returns:
            Cleaned text
        """
        # Remove problematic characters first (faster than later)
        text = text.replace('\x00', '').replace('\r', '')

        # Combine regex operations for efficiency
        # Remove multiple spaces
        text = re.sub(r' {2,}', ' ', text)

        # Remove multiple newlines (keep max 2)
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove leading/trailing whitespace from lines efficiently
        # Only process if there's actually whitespace to remove
        if '  ' in text or text.startswith(' ') or '\n ' in text or ' \n' in text:
            text = '\n'.join(line.strip() for line in text.split('\n'))

        return text.strip()

    def chunk_text(self, text: str, metadata: Dict = None) -> List[Dict[str, Any]]:
        """
        Split text into chunks with overlap (optimized version).

        Args:
            text: Text to chunk
            metadata: Optional metadata to attach to chunks

        Returns:
            List of chunk dictionaries
        """
        if not text:
            return []

        # Clean text first
        text = self.clean_text(text)
        text_len = len(text)

        chunks = []
        start = 0
        chunk_index = 0

        # Pre-compile for faster lookups
        sentence_endings = '. .\n! !\n? ?\n'

        while start < text_len:
            # Calculate end position
            end = min(start + self.chunk_size, text_len)

            # If not the last chunk, try to break at a sentence or paragraph
            if end < text_len:
                # Look for paragraph break first (most preferred)
                para_idx = text.rfind('\n\n', start, end)
                if para_idx > start:
                    end = para_idx + 2
                else:
                    # Look for sentence break (any of . ! ?)
                    # Single backward scan instead of 6 separate rfind() calls
                    best_break = -1
                    search_start = max(start, end - 200)  # Only search last 200 chars

                    for i in range(end - 1, search_start - 1, -1):
                        if i + 1 < text_len:
                            two_char = text[i:i+2]
                            if two_char in ['. ', '.\n', '! ', '!\n', '? ', '?\n']:
                                best_break = i + 2
                                break

                    if best_break > start:
                        end = best_break

            # Extract chunk
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append({
                    'text': chunk_text,
                    'chunk_index': chunk_index,
                    'start_char': start,
                    'end_char': end,
                    'char_count': len(chunk_text),
                    'metadata': metadata.copy() if metadata else None
                })
                chunk_index += 1

            # Move start position (with overlap)
            if end >= text_len:
                break

            new_start = end - self.chunk_overlap

            # Prevent infinite loop: ensure we're making reasonable progress
            # If overlap is too large, skip forward by at least half the chunk size
            min_step = max(self.chunk_size // 2, 100)
            if new_start <= start:
                new_start = start + min_step

            start = new_start

            # Safety check: if we're not making progress, force break
            if start >= text_len:
                break

        return chunks

    def process_document(self, file_path: str, file_type: str) -> Dict[str, Any]:
        """
        Complete document processing: extract, clean, and chunk.

        Args:
            file_path: Path to document
            file_type: File extension

        Returns:
            Dictionary with chunks and metadata
        """
        import time

        # Extract text
        extraction_result = self.extract_text(file_path, file_type)
        text = extraction_result['text']
        metadata = extraction_result['metadata']

        # Chunk text with timing
        print(f"     Starting chunking of {len(text):,} characters...")
        chunk_start = time.time()
        try:
            chunks = self.chunk_text(text, metadata)
            chunk_time = time.time() - chunk_start

            if len(text) > 5000:  # Only show timing for larger documents
                print(f"     ⚡ Chunked {len(text):,} chars into {len(chunks)} chunks in {chunk_time:.3f}s")
        except Exception as e:
            print(f"     ✗ Error during chunking: {e}")
            import traceback
            traceback.print_exc()
            raise

        return {
            'chunks': chunks,
            'metadata': metadata,
            'total_chunks': len(chunks),
            'total_characters': len(text)
        }


