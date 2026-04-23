from typing import Dict
from .pdf_loader import extract_pages
from .chunking import chunk_page
from .vectorizer import build_tfidf_vectors
from .esg_labeler import label_chunks
from .classifier import train_esg_classifier, predict_esg


def ingest_pdf(pdf_path: str, document_id: str):
    """
    Extract pages and convert into structured text chunks.
    """
    all_chunks = []

    for page_number, text in extract_pages(pdf_path):
        page_chunks = chunk_page(
            document_id=document_id,
            page_number=page_number,
            raw_text=text
        )
        all_chunks.extend(page_chunks)

    return all_chunks


def run_full_pipeline(pdf_path: str, document_id: str) -> Dict:
    """
    Full ESG ML pipeline.

    Returns:
    {
        "scores": {"E": int, "S": int, "G": int},
        "full_text": str
    }
    """

    # -------------------------------
    # 1️⃣ Ingestion
    # -------------------------------
    chunks = ingest_pdf(pdf_path, document_id)


    print("\nFIRST 10 CHUNKS\n")

    for c in chunks[:10]:
        print(c.text)
        print("-----")

    if not chunks:
        return {
            "scores": {"E": 0, "S": 0, "G": 0},
            "full_text": ""
        }

    # Combine full extracted text
    full_text = " ".join([chunk.text for chunk in chunks])

    # -------------------------------
    # 2️⃣ Vectorization (TF-IDF)
    # -------------------------------
    vectorizer, vectors = build_tfidf_vectors(chunks)

    # -------------------------------
    # 3️⃣ Weak Labeling
    # -------------------------------
    labeled_chunks = label_chunks(chunks)

    # -------------------------------
    # 4️⃣ Train Classifier
    # -------------------------------
    model, encoder = train_esg_classifier(vectors, labeled_chunks)

    # -------------------------------
    # 5️⃣ Predictions
    # -------------------------------
    predictions = predict_esg(model, encoder, vectors)

    # -------------------------------
    # 6️⃣ Count ESG Categories
    # -------------------------------
    scores = {"E": 0, "S": 0, "G": 0}

    for label in predictions:
        if label in scores:
            scores[label] += 1

    return {
        "scores": scores,
        "full_text": full_text
    }