import os
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from neo4j import AsyncGraphDatabase

from shared.models.retrieval_models import RetrievalResult, RetrievedDocument, RetrievalType

class GraphRetriever:
    def __init__(self, uri: Optional[str] = None, user: Optional[str] = None, password: Optional[str] = None):
        neo4j_uri = uri or os.getenv("NEO4J_URI", "bolt://neo4j:7687")
        neo4j_user = user or os.getenv("NEO4J_USER", "neo4j")
        neo4j_password = password or os.getenv("NEO4J_PASSWORD", "neo4j_password")
        
        try:
            self.driver = AsyncGraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
            self.connected = True
        except Exception as e:
            print(f"Neo4j connection failed: {e}. GraphRetriever running in mock mode.")
            self.driver = None
            self.connected = False
            
        # Mock database representations
        self.documents: Dict[str, dict] = {}
        self.entities: Dict[str, dict] = {} # name -> entity
        self.doc_entity_rels: List[dict] = [] # List of {doc_id, entity_name, weight}
        self.entity_rels: List[dict] = [] # List of {entity_a, entity_b, strength}

    async def setup(self) -> None:
        if not self.connected:
            return
            
        try:
            async with self.driver.session() as session:
                # Unique constraints
                await session.run("CREATE CONSTRAINT UNIQUE_DOC_ID IF NOT EXISTS FOR (d:Document) REQUIRE d.doc_id IS UNIQUE")
                await session.run("CREATE CONSTRAINT UNIQUE_ENTITY_NAME IF NOT EXISTS FOR (e:Entity) REQUIRE e.canonical_name IS UNIQUE")
                
                # Indexes
                await session.run("CREATE INDEX INDEX_ENTITY_NAME IF NOT EXISTS FOR (e:Entity) ON (e.name)")
                await session.run("CREATE INDEX INDEX_TOPIC_NAME IF NOT EXISTS FOR (t:Topic) ON (t.name)")
                print("Neo4j database constraints and indexes created successfully.")
        except Exception as e:
            print(f"Neo4j constraints creation failed: {e}. Switching to mock mode.")
            self.connected = False

    async def index_document_with_entities(self, doc: dict, entities: List[Tuple[str, str]]) -> None:
        doc_id = doc.get("doc_id", str(uuid.uuid4()))
        doc["doc_id"] = doc_id
        
        # Save to mock database
        self.documents[doc_id] = doc
        for name, ent_type in entities:
            self.entities[name] = {"name": name, "type": ent_type, "canonical_name": name}
            self.doc_entity_rels.append({"doc_id": doc_id, "entity_name": name, "weight": 1.0})
            
        if self.connected:
            try:
                async with self.driver.session() as session:
                    # Merge document
                    await session.run(
                        """
                        MERGE (d:Document {doc_id: $doc_id})
                        SET d.title = $title, d.domain = $domain, d.content_summary = $summary
                        """,
                        doc_id=doc_id,
                        title=doc.get("title", ""),
                        domain=doc.get("domain", "tech"),
                        summary=doc["content"][:200]
                    )
                    
                    # Merge entities and relationships
                    for name, ent_type in entities:
                        await session.run(
                            """
                            MERGE (e:Entity {canonical_name: $canonical_name})
                            SET e.name = $name, e.type = $type
                            WITH e
                            MATCH (d:Document {doc_id: $doc_id})
                            MERGE (d)-[r:MENTIONS]->(e)
                            SET r.weight = 1.0
                            """,
                            canonical_name=name,
                            name=name,
                            type=ent_type,
                            doc_id=doc_id
                        )
            except Exception as e:
                print(f"Neo4j index_document failed: {e}")

    async def entity_traversal_retrieve(self, query_entities: List[str], top_k: int = 10, max_hops: int = 2) -> RetrievalResult:
        query_id = uuid.uuid4()
        start_time = datetime.utcnow()
        
        if self.connected:
            try:
                # Cypher query searching documents linked to entities within depth max_hops.
                # Deduplicate and rank documents based on connection weights and hop penalties (0.5 penalty per hop).
                cypher_query = """
                UNWIND $query_entities AS q_ent
                MATCH (e:Entity {name: q_ent})
                MATCH path = (e)-[:RELATED_TO*0..2]-(target:Entity)<-[r:MENTIONS]-(d:Document)
                WITH d, count(path) as path_count, sum(r.weight) as rel_weight, min(length(path)) as depth
                RETURN d.doc_id AS doc_id, d.title AS title, d.domain AS domain, d.content_summary AS summary,
                       (path_count * rel_weight) / (1.0 + (depth * 0.5)) AS score
                ORDER BY score DESC
                LIMIT $top_k
                """
                async with self.driver.session() as session:
                    res = await session.run(cypher_query, query_entities=query_entities, top_k=top_k)
                    records = await res.data()
                    
                    docs = []
                    for rec in records:
                        doc_data = self.documents.get(rec["doc_id"], {})
                        docs.append(RetrievedDocument(
                            doc_id=rec["doc_id"],
                            content=doc_data.get("content", rec["summary"]),
                            score=float(rec["score"]),
                            retrieval_type=RetrievalType.GRAPH,
                            metadata={
                                "title": rec["title"],
                                "domain": rec["domain"]
                            },
                            timestamp=None
                        ))
                        
                    latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
                    return RetrievalResult(
                        query_id=query_id,
                        retrieval_type=RetrievalType.GRAPH,
                        documents=docs,
                        latency_ms=latency,
                        total_candidates=len(records)
                    )
            except Exception as e:
                print(f"Neo4j entity_traversal search failed: {e}. Falling back to mock traversal.")

        # MOCK GRAPH TRAVERSAL
        matched_docs = {}
        for ent in query_entities:
            # Find direct document links
            for rel in self.doc_entity_rels:
                if rel["entity_name"].lower() == ent.lower():
                    doc_id = rel["doc_id"]
                    doc = self.documents.get(doc_id)
                    if doc:
                        # Direct hop: depth = 0, score = weight / 1.0 = 1.0
                        matched_docs[doc_id] = matched_docs.get(doc_id, 0.0) + (rel["weight"] * 1.0)
                        
            # Hop 1: Related entities (mock related entities)
            # Find documents matching related entities
            # In mock mode, let's say entities are related if they appear in the same document
            shared_docs = {}
            for rel in self.doc_entity_rels:
                if rel["entity_name"].lower() == ent.lower():
                    shared_docs[rel["doc_id"]] = rel["weight"]
                    
            for doc_id, w in shared_docs.items():
                for rel in self.doc_entity_rels:
                    if rel["doc_id"] == doc_id and rel["entity_name"].lower() != ent.lower():
                        related_ent = rel["entity_name"]
                        # We have a related entity. Now find docs mentioning this related entity
                        for r2 in self.doc_entity_rels:
                            if r2["entity_name"] == related_ent and r2["doc_id"] != doc_id:
                                r_doc_id = r2["doc_id"]
                                r_doc = self.documents.get(r_doc_id)
                                if r_doc:
                                    # Hop 1: depth = 1, penalty = 0.5 * 1, score = weight / 1.5
                                    matched_docs[r_doc_id] = matched_docs.get(r_doc_id, 0.0) + ((r2["weight"] * w) / 1.5)

        docs = []
        for doc_id, score in sorted(matched_docs.items(), key=lambda x: x[1], reverse=True)[:top_k]:
            doc = self.documents[doc_id]
            docs.append(RetrievedDocument(
                doc_id=doc_id,
                content=doc["content"],
                score=score,
                retrieval_type=RetrievalType.GRAPH,
                metadata={
                    "title": doc.get("title", ""),
                    "domain": doc.get("domain", "")
                },
                timestamp=None
            ))

        latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
        return RetrievalResult(
            query_id=query_id,
            retrieval_type=RetrievalType.GRAPH,
            documents=docs,
            latency_ms=latency,
            total_candidates=len(matched_docs)
        )

    async def relationship_path_retrieve(self, entity_a: str, entity_b: str) -> List[dict]:
        if self.connected:
            try:
                cypher = """
                MATCH path = shortestPath((e1:Entity {name: $ent_a})-[*..3]-(e2:Entity {name: $ent_b}))
                RETURN nodes(path) AS nodes, relationships(path) AS rels
                """
                async with self.driver.session() as session:
                    res = await session.run(cypher, ent_a=entity_a, ent_b=entity_b)
                    return await res.data()
            except Exception:
                pass
        return []

    async def get_entity_neighborhood(self, entity_name: str, depth: int = 2) -> dict:
        if self.connected:
            try:
                cypher = """
                MATCH (e:Entity {name: $name})
                MATCH path = (e)-[*1..2]-(neighbor:Entity)
                RETURN e.name AS source, neighbor.name AS target, labels(neighbor) AS label
                """
                async with self.driver.session() as session:
                    res = await session.run(cypher, name=entity_name)
                    return {"neighbors": await res.data()}
            except Exception:
                pass
        return {"neighbors": []}

    async def close(self):
        if self.driver:
            await self.driver.close()
