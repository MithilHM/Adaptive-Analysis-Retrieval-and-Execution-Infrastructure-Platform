import os
import json
import uuid
from pypdf import PdfReader

NOTES_DIRS = [
    r"C:\Users\Mithil H M\Downloads\4th SEM\DAA\notes\unit 2",
    r"C:\Users\Mithil H M\Downloads\4th SEM\DAA\notes\unit 4"
]
CORPUS_PATH = r"frontend/rag-corpus.json"

def ingest_notes():
    # Load existing corpus
    corpus = []
    if os.path.exists(CORPUS_PATH):
        try:
            with open(CORPUS_PATH, "r", encoding="utf-8") as f:
                corpus = json.load(f)
        except Exception as e:
            print(f"Error reading existing corpus: {e}")

    # Remove any resume document
    original_len = len(corpus)
    corpus = [doc for doc in corpus if "resume" not in doc.get("title", "").lower() and "resume" not in doc.get("source", "").lower()]
    if len(corpus) < original_len:
        print(f"Removed {original_len - len(corpus)} resume document(s) from corpus.")

    # Track existing sources to avoid duplicates
    existing_sources = {doc.get("source") for doc in corpus if "source" in doc}
    
    new_docs_count = 0

    print("Starting PDF parsing...")
    for notes_dir in NOTES_DIRS:
        if not os.path.exists(notes_dir):
            print(f"Notes directory not found: {notes_dir}")
            continue

        print(f"\nScanning directory: {notes_dir}")
        for filename in os.listdir(notes_dir):
            if not filename.lower().endswith(".pdf"):
                continue
                
            if filename in existing_sources:
                print(f"Skipping {filename} (already ingested)")
                continue

            filepath = os.path.join(notes_dir, filename)
            print(f"Parsing: {filename}")
            
            try:
                reader = PdfReader(filepath)
                text_parts = []
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
                
                full_text = "\n".join(text_parts).strip()
                if not full_text:
                    print(f"Warning: No text extracted from {filename}")
                    continue

                doc_id = f"doc-{int(uuid.uuid4().time_low)}-notes"
                doc_entry = {
                    "doc_id": doc_id,
                    "title": os.path.splitext(filename)[0],
                    "content": full_text,
                    "source": filename,
                    "domain": "user",
                    "doc_type": "document",
                    "score": 0.95
                }
                corpus.append(doc_entry)
                new_docs_count += 1
                existing_sources.add(filename)
                print(f"Successfully processed {filename} ({len(full_text)} characters)")
                
            except Exception as e:
                print(f"Error parsing {filename}: {e}")

    # Save updated corpus
    try:
        with open(CORPUS_PATH, "w", encoding="utf-8") as f:
            json.dump(corpus, f, indent=2, ensure_ascii=False)
        print(f"\nIngestion successful! Ingested {new_docs_count} new document(s). Total docs in corpus: {len(corpus)}")
    except Exception as e:
        print(f"Error writing to corpus: {e}")

if __name__ == "__main__":
    ingest_notes()
