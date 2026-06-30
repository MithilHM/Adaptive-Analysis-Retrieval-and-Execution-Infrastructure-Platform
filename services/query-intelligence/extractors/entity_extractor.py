import spacy
from typing import Dict, Any, List

class EntityExtractor:
    def __init__(self):
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except Exception:
            # Fallback if model loading fails in local dev before container setup
            self.nlp = None

    def extract(self, query: str) -> Dict[str, Any]:
        if not self.nlp:
            return {
                "entities": [],
                "entities_raw": [],
                "domains": ["general"],
                "temporal_references": []
            }
            
        doc = self.nlp(query)
        allowed_labels = {"ORG", "PERSON", "PRODUCT", "DATE", "GPE"}
        
        entities_raw = []
        entities = []
        for ent in doc.ents:
            if ent.label_ in allowed_labels:
                entities_raw.append((ent.text, ent.label_))
                entities.append(ent.text)
                
        # 1. Infer domains via entity types and keywords
        domains = set()
        query_lower = query.lower()
        
        tech_keywords = {
            "database", "redis", "postgres", "ai", "machine learning", "llm", "transformer", 
            "kubernetes", "graphql", "rest", "docker", "python", "programming", "software", 
            "vector", "embedding", "graph", "network", "cloud", "server", "api", "opensearch", "neo4j"
        }
        business_keywords = {
            "company", "market", "revenue", "founder", "ceo", "business", "sales", "stock", "corporation"
        }
        history_keywords = {
            "history", "ancient", "war", "century", "president", "king", "dynasty", "emperor"
        }
        code_keywords = {
            "function", "write", "code", "implement", "class", "compile", "dockerfile", "script", "syntax"
        }
        
        if any(w in query_lower for w in tech_keywords):
            domains.add("tech")
        if any(w in query_lower for w in business_keywords):
            domains.add("business")
        if any(w in query_lower for w in history_keywords):
            domains.add("history")
        if any(w in query_lower for w in code_keywords):
            domains.add("code")
            
        # Add based on entity tags
        for _, label in entities_raw:
            if label == "PRODUCT":
                domains.add("tech")
            elif label == "ORG":
                domains.add("business")
                
        if not domains:
            domains.add("general")
            
        # 2. Extract temporal references
        temporal_references = []
        for text, label in entities_raw:
            if label == "DATE":
                temporal_references.append(text)
                
        temporal_keywords = ["recent", "latest", "ago", "yesterday", "today", "now", "current", "historical", "past", "future"]
        for tk in temporal_keywords:
            if f" {tk} " in f" {query_lower} " or query_lower.startswith(tk) or query_lower.endswith(tk):
                if tk not in temporal_references:
                    temporal_references.append(tk)
                    
        return {
            "entities": entities,
            "entities_raw": entities_raw,
            "domains": list(domains),
            "temporal_references": temporal_references
        }
