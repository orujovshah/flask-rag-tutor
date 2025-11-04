"""
Document processing service for text extraction and chunking.
Handles PDF, TXT, MD, and DOCX files.
"""
from pathlib import Path
from typing import List, Dict, Any
import re

# Document parsers
from pypdf import PdfReader
import docx
import markdown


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
        """Extract text from PDF file"""
        try:
            reader = PdfReader(str(file_path))
            text_parts = []
            page_metadata = []

            for page_num, page in enumerate(reader.pages, start=1):
                text = page.extract_text()
                if text.strip():
                    text_parts.append(text)
                    page_metadata.append({
                        'page': page_num,
                        'char_count': len(text)
                    })

            full_text = "\n\n".join(text_parts)

            return {
                'text': full_text,
                'metadata': {
                    'total_pages': len(reader.pages),
                    'pages': page_metadata,
                    'file_type': 'pdf'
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

            # Convert to HTML then strip tags (preserves structure better)
            html = markdown.markdown(md_text)
            # Simple HTML tag removal
            text = re.sub(r'<[^>]+>', '', html)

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
        Clean and normalize text.

        Args:
            text: Raw text to clean

        Returns:
            Cleaned text
        """
        # Remove multiple spaces
        text = re.sub(r' +', ' ', text)

        # Remove multiple newlines (keep max 2)
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Remove leading/trailing whitespace from lines
        lines = [line.strip() for line in text.split('\n')]
        text = '\n'.join(lines)

        # Remove special characters that might cause issues
        # But keep punctuation and common symbols
        text = text.replace('\x00', '')  # Remove null bytes
        text = text.replace('\r', '')    # Remove carriage returns

        return text.strip()

    def chunk_text(self, text: str, metadata: Dict = None) -> List[Dict[str, Any]]:
        """
        Split text into chunks with overlap.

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

        chunks = []
        start = 0
        chunk_index = 0

        while start < len(text):
            # Calculate end position
            end = start + self.chunk_size

            # If not the last chunk, try to break at a sentence or paragraph
            if end < len(text):
                # Look for paragraph break first
                paragraph_break = text.rfind('\n\n', start, end)
                if paragraph_break != -1 and paragraph_break > start:
                    end = paragraph_break + 2

                # Otherwise look for sentence break
                elif True:
                    # Look for sentence-ending punctuation
                    for punct in ['. ', '.\n', '! ', '!\n', '? ', '?\n']:
                        last_punct = text.rfind(punct, start, end)
                        if last_punct != -1 and last_punct > start:
                            end = last_punct + len(punct)
                            break

            # Extract chunk
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunk = {
                    'text': chunk_text,
                    'chunk_index': chunk_index,
                    'start_char': start,
                    'end_char': end,
                    'char_count': len(chunk_text)
                }

                # Add metadata if provided
                if metadata:
                    chunk['metadata'] = metadata.copy()

                chunks.append(chunk)
                chunk_index += 1

            # Move start position (with overlap)
            start = end - self.chunk_overlap if end < len(text) else end

            # Prevent infinite loop
            if start >= len(text):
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
        # Extract text
        extraction_result = self.extract_text(file_path, file_type)
        text = extraction_result['text']
        metadata = extraction_result['metadata']

        # Chunk text
        chunks = self.chunk_text(text, metadata)

        return {
            'chunks': chunks,
            'metadata': metadata,
            'total_chunks': len(chunks),
            'total_characters': len(text)
        }


