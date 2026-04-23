import pdfplumber
from typing import Iterator, Tuple

def extract_pages(pdf_path: str) -> Iterator[Tuple[int, str]]:
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            if text:
                cleaned_text = text.replace("\n", " ").strip()
                yield page_number, cleaned_text