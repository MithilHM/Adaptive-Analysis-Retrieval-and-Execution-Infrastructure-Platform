import { NextResponse } from 'next/server';
import fs from 'fs';
import path from 'path';

const RETRIEVAL_URL = process.env.RETRIEVAL_URL || 'http://retrieval-service:8003';

export async function POST(request: Request) {
  try {
    const { title, content, filename } = await request.json();

    if (!content || !content.trim()) {
      return NextResponse.json({ error: 'Document content is empty' }, { status: 400 });
    }

    // 1. Persist to local rag-corpus.json
    const corpusPath = path.join(process.cwd(), 'rag-corpus.json');
    let corpus = [];
    try {
      if (fs.existsSync(corpusPath)) {
        const fileContent = fs.readFileSync(corpusPath, 'utf8');
        corpus = JSON.parse(fileContent);
      }
    } catch (e) {
      console.error('Error reading rag-corpus.json:', e);
    }

    const docId = `doc-${Date.now()}`;
    const newDoc = {
      doc_id: docId,
      title: title || filename || 'Untitled',
      content: content,
      source: filename || 'upload',
      domain: 'user',
      doc_type: 'document',
      score: 0.95
    };
    corpus.push(newDoc);

    try {
      fs.writeFileSync(corpusPath, JSON.stringify(corpus, null, 2), 'utf8');
    } catch (e) {
      console.error('Error writing rag-corpus.json:', e);
    }

    // 2. Sync to python retrieval service (if available)
    const payload = {
      documents: [
        {
          title: title || filename || 'Untitled',
          content: content,
          source: filename || 'upload',
          domain: 'user',
          doc_type: 'document'
        }
      ]
    };

    let data = { chunks: 1 };
    try {
      const res = await fetch(`${RETRIEVAL_URL}/api/v1/ingest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        data = await res.json();
      }
    } catch (err) {
      console.warn("Backend retrieval service ingest failed, proceeding with local persistence:", err);
    }

    return NextResponse.json({ ...data, persistedLocal: true, docId });
  } catch (error: any) {
    return NextResponse.json({ error: error.message || 'Failed to ingest document' }, { status: 500 });
  }
}
