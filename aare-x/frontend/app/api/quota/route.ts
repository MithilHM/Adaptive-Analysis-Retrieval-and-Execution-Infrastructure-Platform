import { NextResponse } from 'next/server';

// Proxies the LLM gateway's per-provider quota status so the UI can show a
// "Gemini free-tier budget" badge without a CORS/cross-origin call from the browser.
const LLM_GATEWAY_URL = process.env.LLM_GATEWAY_URL || 'http://localhost:8007';

export async function GET() {
  try {
    const res = await fetch(`${LLM_GATEWAY_URL}/api/v1/quota`, {
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) throw new Error(`gateway ${res.status}`);
    return NextResponse.json(await res.json());
  } catch (err: any) {
    // Gateway down or quota store unavailable — report unknown rather than erroring.
    return NextResponse.json({ _unavailable: true, error: err?.message ?? 'unreachable' });
  }
}
