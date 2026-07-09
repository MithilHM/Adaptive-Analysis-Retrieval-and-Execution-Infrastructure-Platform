import { NextResponse } from 'next/server';

const RETRIEVAL_URL = process.env.RETRIEVAL_URL || 'http://retrieval-service:8003';

export async function POST(request: Request) {
  try {
    const { title, content, filename } = await request.json();

    if (!content || !content.trim()) {
      return NextResponse.json({ error: 'Document content is empty' }, { status: 400 });
    }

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

    const res = await fetch(`${RETRIEVAL_URL}/api/v1/ingest`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Retrieval service error: ${errText}`);
    }

    const data = await res.json();
    return NextResponse.json(data);
  } catch (error: any) {
    return NextResponse.json({ error: error.message || 'Failed to ingest document' }, { status: 500 });
  }
}
