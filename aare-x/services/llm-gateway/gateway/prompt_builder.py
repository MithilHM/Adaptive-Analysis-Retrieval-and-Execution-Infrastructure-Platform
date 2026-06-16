from typing import List, Dict, Any
from shared.models.query_models import QueryType

class PromptBuilder:
    @staticmethod
    def build_prompt(
        query: str,
        documents: List[Dict[str, Any]], # List of dict or RetrievedDocument representations
        query_type: QueryType,
        token_allocation: Dict[str, Any]
    ) -> Dict[str, Any]:
        # 1. Base system prompt
        system = (
            "You are AARE-X, a precise AI assistant that only answers based on provided context. "
            "Always cite sources using [Doc N] notation. If context doesn't contain enough information, "
            "say so explicitly."
        )

        # 2. Add structural formatting instructions by query type
        format_instr = ""
        if query_type == QueryType.FACTUAL:
            format_instr = "Provide a concise answer based on the context. Limit to a maximum of 2 paragraphs."
        elif query_type == QueryType.COMPARATIVE:
            format_instr = "Provide a structured comparison. If comparing more than 3 items, format the comparison as a markdown table."
        elif query_type == QueryType.RESEARCH:
            format_instr = "Synthesize a detailed research answer. Structure your response with 'Key Findings', 'Details', and 'Limitations' sections."
        elif query_type == QueryType.ANALYTICAL:
            format_instr = "Perform an analytical review. Walk through your reasoning step-by-step."
        elif query_type == QueryType.CODE:
            format_instr = "Provide a clean code block matching the request first, followed by a brief bullet-point explanation."
        elif query_type == QueryType.MULTI_HOP:
            format_instr = "Synthesize multi-hop logical deductions. Walk through: Step 1: ... Step 2: ... Therefore: ..."
        else:
            format_instr = "Provide a clear and grounded response."

        # 3. Format the context document block
        context_block = "Provided Context:\n"
        for idx, doc in enumerate(documents):
            doc_id = doc.get("doc_id") if isinstance(doc, dict) else getattr(doc, "doc_id", f"id-{idx}")
            content = doc.get("content") if isinstance(doc, dict) else getattr(doc, "content", "")
            
            meta = doc.get("metadata", {}) if isinstance(doc, dict) else getattr(doc, "metadata", {})
            title = meta.get("title", "") if meta else ""
            source = meta.get("source", "") if meta else ""
            
            context_block += f"[Doc {idx + 1}] (Title: {title or doc_id} | Source: {source})\n"
            context_block += f"{content}\n\n"

        user_content = (
            f"{format_instr}\n\n"
            f"{context_block}"
            f"Query: {query}\n"
            f"Answer:"
        )

        # Token count estimate (words * 1.3)
        estimated_tokens = int(len((system + user_content).split()) * 1.3)

        return {
            "system": system,
            "user": user_content,
            "estimated_tokens": estimated_tokens
        }
