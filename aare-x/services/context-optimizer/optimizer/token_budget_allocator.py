from typing import Dict, List, Any
from shared.models.query_models import QueryType
from shared.models.retrieval_models import RetrievedDocument

class TokenBudgetAllocator:
    # Ratios matching specifications: context, instructions, output
    RATIOS = {
        QueryType.FACTUAL: {"context": 0.6, "instructions": 0.15, "output": 0.25},
        QueryType.COMPARATIVE: {"context": 0.55, "instructions": 0.2, "output": 0.25},
        QueryType.RESEARCH: {"context": 0.65, "instructions": 0.15, "output": 0.20},
        QueryType.CODE: {"context": 0.5, "instructions": 0.15, "output": 0.35}
    }

    @classmethod
    def allocate(
        cls,
        total_budget: int,
        documents: List[RetrievedDocument],
        query_type: QueryType
    ) -> Dict[str, Any]:
        # Get query specific ratio profile
        ratios = cls.RATIOS.get(query_type, {"context": 0.6, "instructions": 0.15, "output": 0.25})

        context_tokens = int(total_budget * ratios["context"])
        instruction_tokens = int(total_budget * ratios["instructions"])
        output_tokens = int(total_budget * ratios["output"])

        allocated_docs = []
        accumulated_tokens = 0

        # Select documents that fit within the context budget
        for doc in documents:
            # Estimate tokens
            words = doc.content.split()
            tokens = int(len(words) * 1.3)
            
            if accumulated_tokens + tokens <= context_tokens or not allocated_docs:
                allocated_docs.append(doc)
                accumulated_tokens += tokens
            else:
                break

        # Calculate budget per document
        per_doc_budget = int(context_tokens / max(1, len(allocated_docs)))

        return {
            "context_tokens": context_tokens,
            "instruction_tokens": instruction_tokens,
            "output_tokens": output_tokens,
            "allocated_documents": [doc.model_dump() for doc in allocated_docs],
            "per_doc_budget": per_doc_budget
        }
