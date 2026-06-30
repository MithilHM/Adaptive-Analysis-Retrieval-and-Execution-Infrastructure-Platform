from typing import Dict, List, Any
from shared.models.retrieval_models import RetrievedDocument, RetrievalResult, RetrievalType

class ReciprocRankFusion:
    @staticmethod
    def fuse(
        results: Dict[RetrievalType, RetrievalResult],
        weights: Dict[RetrievalType, float],
        top_k: int = 20
    ) -> List[RetrievedDocument]:
        # RRF parameter constant
        k = 60
        
        # doc_id -> (document_obj, combined_rrf_score, provenance_dict)
        fused_docs: Dict[str, tuple] = {}

        # 1. Compute ranks per source and score them
        for source_type, result in results.items():
            if not result or not result.documents:
                continue
                
            weight = weights.get(source_type, 1.0)
            
            # Sort documents in source by score (descending) to establish ranks
            sorted_docs = sorted(result.documents, key=lambda x: x.score, reverse=True)
            
            for rank_idx, doc in enumerate(sorted_docs):
                rank = rank_idx + 1 # 1-based rank
                rrf_component = float(weight / (k + rank))
                
                doc_id = doc.doc_id
                
                if doc_id not in fused_docs:
                    # Initialize document record
                    # Create a copy of the metadata to write provenance
                    meta = doc.metadata.copy() if doc.metadata else {}
                    meta["provenance"] = {source_type.value: {"rank": rank, "rrf_score": rrf_component}}
                    meta["sources_contributed"] = [source_type.value]
                    
                    new_doc = RetrievedDocument(
                        doc_id=doc_id,
                        content=doc.content,
                        score=rrf_component, # Initial score
                        retrieval_type=doc.retrieval_type,
                        metadata=meta,
                        timestamp=doc.timestamp
                    )
                    fused_docs[doc_id] = (new_doc, rrf_component)
                else:
                    # Update existing document score and provenance
                    existing_doc, current_score = fused_docs[doc_id]
                    meta = existing_doc.metadata
                    
                    if "provenance" not in meta:
                        meta["provenance"] = {}
                    if "sources_contributed" not in meta:
                        meta["sources_contributed"] = []
                        
                    meta["provenance"][source_type.value] = {"rank": rank, "rrf_score": rrf_component}
                    meta["sources_contributed"].append(source_type.value)
                    
                    new_score = current_score + rrf_component
                    existing_doc.score = new_score
                    
                    fused_docs[doc_id] = (existing_doc, new_score)

        # 2. Sort by combined RRF score descending
        sorted_fused = sorted(fused_docs.values(), key=lambda x: x[1], reverse=True)
        
        # 3. Extract top_k documents
        output_docs = [item[0] for item in sorted_fused[:top_k]]
        return output_docs
