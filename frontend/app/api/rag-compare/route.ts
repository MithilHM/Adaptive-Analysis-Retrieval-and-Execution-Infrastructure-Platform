import { NextResponse } from 'next/server';

// Proxies the retrieval service's multi-architecture RAG comparison so the browser
// avoids a cross-origin call. Server-side base URL points at the published port.
const RETRIEVAL_URL = process.env.RETRIEVAL_URL || 'http://retrieval-service:8003';

export async function POST(request: Request) {
  let body: any = {};
  try {
    body = await request.json();
  } catch {
    /* empty body */
  }
  const query = (body?.query || body?.query_text || '').trim();
  if (!query) {
    return NextResponse.json({ error: 'Empty query' }, { status: 400 });
  }

  try {
    const res = await fetch(`${RETRIEVAL_URL}/api/v1/rag/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query_text: query,
        query_type: body?.query_type || 'RESEARCH',
        top_k: body?.top_k || 5,
        arms: body?.arms, // undefined => all arms
      }),
      // RAG comparison fans out 4 arms + LLM judging — allow generous time.
      signal: AbortSignal.timeout(120000),
    });
    if (!res.ok) {
      const text = await res.text();
      return NextResponse.json({ error: `retrieval ${res.status}: ${text.slice(0, 300)}` }, { status: 502 });
    }
    return NextResponse.json(await res.json());
  } catch (err: any) {
    return NextResponse.json(
      { error: `AARE-X backend unreachable: ${err?.message ?? 'unknown'}` },
      { status: 502 },
    );
  }
}
