import pytest
from app.parsing import parse_document
from fpdf import FPDF


def _pdf() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=14)
    pdf.multi_cell(w=0, h=8, text="Mara Ellison keeps the maps.")
    pdf.add_page()
    pdf.multi_cell(w=0, h=8, text="The digitization budget is 1.8 million dollars.")
    return bytes(pdf.output())


def test_text_and_markdown_have_no_page_number():
    pages = parse_document("note.md", b"# Title\n\nHello archive.")
    assert pages == [(None, "# Title\n\nHello archive.")]
    assert parse_document("plain.txt", b"Line one.") == [(None, "Line one.")]


def test_pdf_pages_are_numbered():
    pages = parse_document("archive.pdf", _pdf())
    assert pages[0][0] == 1
    assert "Mara Ellison" in pages[0][1]
    assert pages[1][0] == 2
    assert "1.8 million" in pages[1][1]


def test_rejects_unsupported_and_binary_text():
    with pytest.raises(ValueError, match="PDF"):
        parse_document("notes.exe", b"hello")
    with pytest.raises(ValueError, match="binary"):
        parse_document("notes.txt", b"hello\x00world")
