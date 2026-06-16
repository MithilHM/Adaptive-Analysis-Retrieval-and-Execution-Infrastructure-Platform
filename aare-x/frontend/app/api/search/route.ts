import { NextResponse } from 'next/server';

export async function POST(request: Request) {
  try {
    const { query } = await request.json();
    const apiKey = process.env.GEMINI_API_KEY || process.env.NEXT_PUBLIC_GEMINI_API_KEY;

    if (!apiKey) {
      return NextResponse.json(
        { error: 'Gemini API Key not found in environment. Please add GEMINI_API_KEY to your .env file.' },
        { status: 400 }
      );
    }

    const systemPrompt = `
You are the AARE-X (Adaptive Autonomous Retrieval Engine) backend query planner and synthesizer.
Given the search query: "${query}"

You need to analyze this query and simulate/generate the search engine metrics and responses for three retrieval tracks:
1. Keyword Search (BM25)
2. Vector Search (Dense)
3. Graph Search (Knowledge)
And the fused/routed track: AARE-X (which uses an adaptive hybrid mix).

You must return a valid JSON object ONLY. Do not include any markdown formatting like \`\`\`json. The JSON must match the following TypeScript interface:

interface SearchAnalysisResponse {
  // Multi-engine matching confidence scores (0 to 100)
  bm25Score: number;
  vectorScore: number;
  graphScore: number;

  // Comparison Match Rate Percentages (0 to 100)
  aarexMatch: number;
  legacyMatch: number;
  genericMatch: number;
  ragMatch: number;

  // Token stats
  tokensSaved: number;
  tokensSavedPercent: number; // 0 to 100
  originalTokens: number;
  prunedTokens: number;
  sentTokens: number;

  // Hallucination Risk percentages
  aarexRisk: number;
  genericRisk: number;

  // Latency metrics in ms
  pipelineLatency: number;
  totalLatency: number;
  legacyLatency: number;

  // Node stages executed
  stages: string[];

  // Actual search results / answers under each engine
  aareResponse: string;    // Grounded synthesis, cite sources using [Doc-1], [Doc-2]
  vectorResponse: string;  // Dense search answer (may lack structured relations or exact keyword matches)
  graphResponse: string;   // Knowledge graph answer (highly structured entities and links, but text may be dry)
  keywordResponse: string; // BM25 keyword-matching answer (rigid, word-based search, lacks semantic understanding)
}
`;

    const response = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          contents: [
            {
              parts: [
                {
                  text: systemPrompt,
                },
              ],
            },
          ],
          generationConfig: {
            responseMimeType: 'application/json',
          },
        }),
      }
    );

    if (!response.ok) {
      const errorText = await response.text();
      return NextResponse.json({ error: `Gemini API error: ${errorText}` }, { status: 500 });
    }

    const data = await response.json();
    const resultText = data.candidates?.[0]?.content?.parts?.[0]?.text;

    if (!resultText) {
      return NextResponse.json({ error: 'Failed to extract text from Gemini response' }, { status: 500 });
    }

    const parsedData = JSON.parse(resultText.trim());
    return NextResponse.json(parsedData);
  } catch (error: any) {
    return NextResponse.json({ error: error.message || 'Internal Server Error' }, { status: 500 });
  }
}
