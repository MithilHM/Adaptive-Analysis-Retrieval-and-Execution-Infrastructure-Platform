#!/usr/bin/env python3
import os
import sys
import json
import urllib.request
import urllib.error
from pypdf import PdfReader

BASE_URL = os.getenv("RETRIEVAL_URL", "http://localhost:8003").rstrip("/")
ENDPOINT = f"{BASE_URL}/api/v1/ingest"

UNIT_FOLDERS = [
    r"c:\Adaptive-Analysis-Retrieval-and-Execution-Infrastructure-Platform\unit 1",
    r"c:\Adaptive-Analysis-Retrieval-and-Execution-Infrastructure-Platform\unit 2",
    r"c:\Adaptive-Analysis-Retrieval-and-Execution-Infrastructure-Platform\unit 3",
    r"c:\Adaptive-Analysis-Retrieval-and-Execution-Infrastructure-Platform\unit 4",
    r"c:\Adaptive-Analysis-Retrieval-and-Execution-Infrastructure-Platform\unit 5"
]

def extract_pdf_text(path: str) -> str:
    try:
        reader = PdfReader(path)
        text_parts = []
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n\n".join(text_parts)
    except Exception as e:
        print(f"Error reading PDF {path}: {e}")
        return ""

def post_document(title: str, content: str, filename: str) -> dict:
    payload = {
        "documents": [{
            "title": title,
            "content": content,
            "source": filename,
            "domain": "academic",
            "doc_type": "lecture_note"
        }]
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    # Allow 5 minutes timeout for backend pacing
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    print(f"Scanning directories for PDF files...")
    pdf_files = []
    for folder in UNIT_FOLDERS:
        if not os.path.exists(folder):
            print(f"Warning: folder does not exist: {folder}")
            continue
        for fname in sorted(os.listdir(folder)):
            if fname.lower().endswith(".pdf"):
                pdf_files.append((os.path.join(folder, fname), fname))
    
    if not pdf_files:
        print("No PDF files found in the specified directories.")
        return 0
        
    print(f"Found {len(pdf_files)} PDF files to ingest.")
    
    # Track titles we've processed to skip duplicates / conceptually identical files if needed.
    # In this case we can keep all since they are different topics.
    success_count = 0
    total_chunks = 0
    
    for idx, (path, fname) in enumerate(pdf_files):
        title = os.path.splitext(fname)[0]
        print(f"\n[{idx+1}/{len(pdf_files)}] Processing: {fname} ...")
        
        content = extract_pdf_text(path)
        char_count = len(content)
        if char_count < 10:
            print(f"Skipping empty or unreadable PDF: {fname}")
            continue
            
        print(f"Extracted {char_count} characters. Submitting to {ENDPOINT} ...")
        try:
            res = post_document(title, content, fname)
            chunks = res.get("chunks", 0)
            print(f"Success! Ingested into {chunks} chunks.")
            success_count += 1
            total_chunks += chunks
        except Exception as e:
            print(f"Failed to ingest {fname}: {e}")
            
    print(f"\nIngestion summary:")
    print(f"Successfully processed {success_count} / {len(pdf_files)} files.")
    print(f"Total chunks indexed: {total_chunks}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
