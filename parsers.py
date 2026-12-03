import os
import re
from collections import Counter
import docx
import pymupdf
from pptx import Presentation


class DocumentParser:
    """Document text extraction and export manager."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt"}
    EXPORT_EXTENSIONS = {".docx", ".txt"}
    MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB safety cap

    @staticmethod
    def _validate_input_file(file_path: str) -> str:
        if not file_path or not isinstance(file_path, str):
            raise ValueError("Invalid file path.")
        abs_path = os.path.abspath(file_path)
        if not os.path.isfile(abs_path):
            raise FileNotFoundError(f"File not found: {abs_path}")
        size = os.path.getsize(abs_path)
        if size > DocumentParser.MAX_FILE_SIZE_BYTES:
            raise ValueError(
                f"File exceeds maximum allowed size ({DocumentParser.MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB)."
            )
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in DocumentParser.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file format: {ext}")
        return ext

    @staticmethod
    def extract_text(file_path: str) -> str:
        ext = DocumentParser._validate_input_file(file_path)
        if ext == ".pdf":
            return DocumentParser._parse_pdf_fast(file_path)
        elif ext == ".docx":
            return DocumentParser._parse_docx(file_path)
        elif ext == ".pptx":
            return DocumentParser._parse_pptx(file_path)
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def export_text(text: str, file_path: str):
        """Exports given string content to standard TXT or Microsoft Word DOCX format."""
        if not file_path or not isinstance(file_path, str):
            raise ValueError("Invalid export file path.")
        abs_path = os.path.abspath(file_path)
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in DocumentParser.EXPORT_EXTENSIONS:
            raise ValueError(f"Unsupported export format: {ext}")

        parent = os.path.dirname(abs_path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        if ext == ".docx":
            doc = docx.Document()
            for line in text.split("\n"):
                if line.strip():
                    doc.add_paragraph(line)
            doc.save(abs_path)
        else:
            with open(abs_path, "w", encoding="utf-8") as f:
                f.write(text)

    @staticmethod
    def _clean_pdf_text(pages_text: list[str]) -> str:
        """Strips repeated headers/footers, de-hyphenates line wraps, and normalizes paragraphs."""
        if not pages_text:
            return ""

        # Detect repeated short header/footer lines on multi-page PDFs
        cleaned_pages = []
        if len(pages_text) >= 3:
            first_lines = Counter()
            last_lines = Counter()
            split_pages = []
            for p in pages_text:
                lines = [ln.strip() for ln in p.splitlines() if ln.strip()]
                split_pages.append(lines)
                if lines:
                    first_lines[lines[0]] += 1
                    last_lines[lines[-1]] += 1

            threshold = max(2, int(len(pages_text) * 0.6))
            repeated_headers = {
                ln for ln, cnt in first_lines.items() if cnt >= threshold and len(ln) <= 80
            }
            repeated_footers = {
                ln for ln, cnt in last_lines.items() if cnt >= threshold and len(ln) <= 80
            }
            page_num_re = re.compile(r"^(?:page\s*)?\d+(?:\s*(?:/|of)\s*\d+)?$", re.IGNORECASE)

            for lines in split_pages:
                if lines and (lines[0] in repeated_headers or page_num_re.match(lines[0])):
                    lines = lines[1:]
                if lines and (lines[-1] in repeated_footers or page_num_re.match(lines[-1])):
                    lines = lines[:-1]
                cleaned_pages.append("\n".join(lines))
        else:
            cleaned_pages = pages_text

        joined = "\n\n".join(p for p in cleaned_pages if p.strip())
        joined = joined.replace("\r\n", "\n").replace("\r", "\n")

        # De-hyphenate words split across line breaks (e.g. "exam-\nple" -> "example")
        joined = re.sub(r"([A-Za-z])-\s*\n\s*([A-Za-z])", r"\1\2", joined)

        # Unwrap single newlines inside paragraphs while preserving paragraph breaks
        paragraphs = re.split(r"\n{2,}", joined)
        normalized_paragraphs = []
        for para in paragraphs:
            lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
            if lines:
                normalized_paragraphs.append(" ".join(lines))

        return "\n\n".join(normalized_paragraphs)

    @staticmethod
    def _parse_pdf_fast(file_path: str) -> str:
        with pymupdf.open(file_path) as doc:
            pages_text = [page.get_text("text", sort=True) for page in doc]
        return DocumentParser._clean_pdf_text(pages_text)

    @staticmethod
    def _parse_docx(file_path: str) -> str:
        doc = docx.Document(file_path)
        parts = []
        for p in doc.paragraphs:
            txt = p.text.strip()
            if not txt:
                continue
            style_name = (p.style.name or "").lower() if p.style else ""
            is_list = "list" in style_name or (
                p._p.pPr is not None and p._p.pPr.numPr is not None
            )
            if is_list:
                parts.append(f"• {txt}")
            else:
                parts.append(txt)

        for table in doc.tables:
            seen_cells = set()
            table_rows = []
            for row in table.rows:
                row_texts = []
                for cell in row.cells:
                    cell_id = id(cell._tc)
                    if cell_id in seen_cells:
                        continue
                    seen_cells.add(cell_id)
                    cell_text = " ".join(
                        p.text.strip() for p in cell.paragraphs if p.text.strip()
                    )
                    if cell_text:
                        row_texts.append(cell_text)
                if row_texts:
                    table_rows.append(" | ".join(row_texts))
            if table_rows:
                parts.append("\n".join(table_rows))

        return "\n\n".join(parts)

    @staticmethod
    def _parse_pptx(file_path: str) -> str:
        prs = Presentation(file_path)
        text_runs = []
        for idx, slide in enumerate(prs.slides, start=1):
            slide_blocks = []
            shapes = sorted(
                slide.shapes,
                key=lambda s: (getattr(s, "top", 0) or 0, getattr(s, "left", 0) or 0),
            )
            for shape in shapes:
                if shape.has_text_frame:
                    frame_lines = []
                    for paragraph in shape.text_frame.paragraphs:
                        ptxt = paragraph.text.strip()
                        if not ptxt:
                            continue
                        level = getattr(paragraph, "level", 0) or 0
                        if level > 0:
                            indent = "    " * level
                            frame_lines.append(f"{indent}• {ptxt}")
                        else:
                            frame_lines.append(ptxt)
                    if frame_lines:
                        slide_blocks.append("\n".join(frame_lines))
                if shape.has_table:
                    table_lines = []
                    for row in shape.table.rows:
                        row_texts = [
                            cell.text.strip() for cell in row.cells if cell.text.strip()
                        ]
                        if row_texts:
                            table_lines.append(" | ".join(row_texts))
                    if table_lines:
                        slide_blocks.append("\n".join(table_lines))

            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    slide_blocks.append(f"Notes:\n{notes}")

            if slide_blocks:
                text_runs.append(f"━━ Slide {idx} ━━\n\n" + "\n\n".join(slide_blocks))

        return "\n\n\n".join(text_runs)
