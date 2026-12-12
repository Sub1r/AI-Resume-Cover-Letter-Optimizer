from pypdf import PdfReader
from docx import Document


def _reset_stream(uploaded_file) -> None:
    if hasattr(uploaded_file, "seek"):
        try:
            uploaded_file.seek(0)
        except Exception:
            pass


def extract_text_from_txt(uploaded_file):
    return uploaded_file.read().decode("utf-8")


def extract_text_from_pdf(uploaded_file):
    reader = PdfReader(uploaded_file)
    text = ""

    for page in reader.pages:
        page_text = page.extract_text()

        if page_text:
            text += page_text + "\n"

    return text


def extract_text_from_docx(uploaded_file):
    document = Document(uploaded_file)
    text = ""

    for paragraph in document.paragraphs:
        text += paragraph.text + "\n"

    # Many resume templates arrange contact info, skills, and history in
    # tables; extract unique cell blocks so table content is not lost.
    seen_cells = set()
    for table in document.tables:
        for row in table.rows:
            row_parts = []
            for cell in row.cells:
                cell_id = id(cell._tc)
                if cell_id in seen_cells:
                    continue
                seen_cells.add(cell_id)
                cell_text = cell.text.strip()
                if cell_text:
                    row_parts.append(cell_text)
            if row_parts:
                text += " | ".join(row_parts) + "\n"

    return text


def extract_text_from_file(uploaded_file):
    file_name = uploaded_file.name.lower()
    _reset_stream(uploaded_file)

    if file_name.endswith(".txt"):
        try:
            return extract_text_from_txt(uploaded_file).lstrip("\ufeff")
        except UnicodeDecodeError:
            _reset_stream(uploaded_file)
            return uploaded_file.read().decode("cp1252", errors="replace")

    if file_name.endswith(".pdf"):
        return extract_text_from_pdf(uploaded_file)

    if file_name.endswith(".docx"):
        return extract_text_from_docx(uploaded_file)

    return ""
