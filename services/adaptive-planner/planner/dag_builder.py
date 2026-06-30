import uuid
from datetime import datetime
from typing import Dict, Any, List
import networkx as nx

from shared.models.dag_models import ExecutionDAG, DAGNode, NodeType
from planner.decision_engine import PlannerDecision

class DAGBuilder:
    @staticmethod
    def build_dag(query_id: uuid.UUID, decision: PlannerDecision) -> ExecutionDAG:
        G = nx.DiGraph()

        # Step 1: ALWAYS n_cache_check
        G.add_node("n_cache_check", type=NodeType.CACHE_CHECK, config={})

        # Step 2: Parallel retrieval nodes (depend on n_cache_check only)
        retrieval_nodes = []
        
        if decision.use_bm25:
            G.add_node(
                "n_retrieve_bm25", 
                type=NodeType.RETRIEVE_BM25, 
                config={"top_k": decision.top_k_retrieval, "weight": decision.bm25_weight}
            )
            G.add_edge("n_cache_check", "n_retrieve_bm25")
            retrieval_nodes.append("n_retrieve_bm25")
            
        if decision.use_vector:
            G.add_node(
                "n_retrieve_vector", 
                type=NodeType.RETRIEVE_VECTOR, 
                config={"top_k": decision.top_k_retrieval, "weight": decision.vector_weight, "model": "all-MiniLM-L6-v2"}
            )
            G.add_edge("n_cache_check", "n_retrieve_vector")
            retrieval_nodes.append("n_retrieve_vector")
            
        if decision.use_graph:
            G.add_node(
                "n_retrieve_graph", 
                type=NodeType.RETRIEVE_GRAPH, 
                config={"top_k": decision.top_k_retrieval, "weight": decision.graph_weight, "max_hops": 2}
            )
            G.add_edge("n_cache_check", "n_retrieve_graph")
            retrieval_nodes.append("n_retrieve_graph")
            
        if decision.use_temporal:
            G.add_node(
                "n_retrieve_temporal", 
                type=NodeType.RETRIEVE_TEMPORAL, 
                config={"top_k": 5, "weight": decision.temporal_weight, "recency_days": 30}
            )
            G.add_edge("n_cache_check", "n_retrieve_temporal")
            retrieval_nodes.append("n_retrieve_temporal")

        # Step 3: Fusion node (depends on all active retrieval nodes)
        # Type is RERANK as specified
        G.add_node(
            "n_fusion",
            type=NodeType.RERANK,
            config={
                "method": "RRF",
                "weights": {
                    "bm25": decision.bm25_weight,
                    "vector": decision.vector_weight,
                    "graph": decision.graph_weight,
                    "temporal": decision.temporal_weight
                }
            }
        )
        for r_node in retrieval_nodes:
            G.add_edge(r_node, "n_fusion")

        # Step 4: n_rerank (depends on n_fusion)
        last_node = "n_fusion"
        if decision.enable_reranking:
            G.add_node(
                "n_rerank",
                type=NodeType.RERANK,
                config={"model": decision.reranking_model, "top_k": decision.top_k_retrieval}
            )
            G.add_edge("n_fusion", "n_rerank")
            last_node = "n_rerank"

        # Step 5: n_verify (depends on last_node)
        if decision.enable_verification:
            G.add_node(
                "n_verify",
                type=NodeType.VERIFY,
                config={"threshold": decision.verification_threshold, "max_retries": 2}
            )
            G.add_edge(last_node, "n_verify")
            last_node = "n_verify"

        # Step 6: n_compress (depends on last_node)
        G.add_node(
            "n_compress",
            type=NodeType.COMPRESS,
            config={"token_budget": decision.token_budget}
        )
        G.add_edge(last_node, "n_compress")
        last_node = "n_compress"

        # Step 7: n_generate (depends on n_compress)
        G.add_node(
            "n_generate",
            type=NodeType.GENERATE,
            config={"model": "claude-sonnet-4-20250514", "max_tokens": 1500}
        )
        G.add_edge(last_node, "n_generate")

        # Step 8: n_cache_write (depends on n_compress, runs in parallel to n_generate)
        G.add_node(
            "n_cache_write",
            type=NodeType.CACHE_WRITE,
            config={"ttl": 1800}
        )
        G.add_edge(last_node, "n_cache_write")

        # VALIDATIONS
        assert nx.is_directed_acyclic_graph(G), "Built graph is not a cycle-free DAG!"
        
        # Verify reachability of all nodes from cache_check
        nodes = list(G.nodes)
        for n in nodes:
            if n != "n_cache_check":
                assert nx.has_path(G, "n_cache_check", n), f"Node '{n}' is unreachable from 'n_cache_check'!"

        # Compute critical path (longest path by hop count)
        crit_path = nx.dag_longest_path(G)

        # Convert to Pydantic list of DAGNode
        pydantic_nodes = []
        for node_id in G.nodes:
            node_data = G.nodes[node_id]
            # Get node dependencies (predecessors in DiGraph)
            deps = list(G.predecessors(node_id))
            
            pydantic_nodes.append(DAGNode(
                node_id=node_id,
                node_type=node_data["type"],
                dependencies=deps,
                config=node_data["config"],
                status="pending"
            ))

        dag_id = uuid.uuid4()
        return ExecutionDAG(
            dag_id=dag_id,
            query_id=query_id,
            nodes=pydantic_nodes,
            planner_strategy=decision.strategy_name,
            created_at=datetime.utcnow(),
            status="pending"
        )

    @staticmethod
    def visualize_dag(dag: ExecutionDAG) -> Dict[str, Any]:
        # Formulate ReactFlow JSON representation
        nodes_rf = []
        edges_rf = []

        # Maps task status to specific terminal colors
        # pending=gray, running=cyan, done=green, failed=red
        status_colors = {
            "pending": "#3F444D", # Slate gray
            "running": "#00D4FF", # Neon cyan
            "done": "#00FF88",    # Emerald green
            "failed": "#FF4444"   # Red
        }

        # Level mapping for deterministic vertical layouts
        # y positions are mapped based on node dependencies / execution ordering
        level_map = {
            NodeType.CACHE_CHECK: 0,
            NodeType.RETRIEVE_BM25: 1,
            NodeType.RETRIEVE_VECTOR: 1,
            NodeType.RETRIEVE_GRAPH: 1,
            NodeType.RETRIEVE_TEMPORAL: 1,
            NodeType.RERANK: 2, # Note: n_fusion is RERANK, n_rerank is RERANK. We handle duplicate levels:
            NodeType.VERIFY: 3,
            NodeType.COMPRESS: 4,
            NodeType.GENERATE: 5,
            NodeType.CACHE_WRITE: 5
        }

        # Build map of node ids to make coordinate layout robust
        retrieval_count = 0
        retrieval_idx = 0
        for node in dag.nodes:
            if node.node_type in [NodeType.RETRIEVE_BM25, NodeType.RETRIEVE_VECTOR, NodeType.RETRIEVE_GRAPH, NodeType.RETRIEVE_TEMPORAL]:
                retrieval_count += 1

        for node in dag.nodes:
            node_id = node.node_id
            status = node.status
            color = status_colors.get(status, "#3F444D")
            
            # X & Y Coordinate positioning
            x = 250
            y = 50
            
            n_type = node.node_type
            
            if n_type == NodeType.CACHE_CHECK:
                x = 250
                y = 50
            elif n_type in [NodeType.RETRIEVE_BM25, NodeType.RETRIEVE_VECTOR, NodeType.RETRIEVE_GRAPH, NodeType.RETRIEVE_TEMPORAL]:
                # Parallel alignment
                spacing = 160
                total_w = (retrieval_count - 1) * spacing
                x = int(250 - (total_w / 2) + (retrieval_idx * spacing))
                y = 150
                retrieval_idx += 1
            elif node_id == "n_fusion":
                x = 250
                y = 250
            elif node_id == "n_rerank":
                x = 250
                y = 330
            elif n_type == NodeType.VERIFY:
                x = 250
                y = 410
            elif n_type == NodeType.COMPRESS:
                x = 250
                y = 490
            elif n_type == NodeType.GENERATE:
                x = 170
                y = 580
            elif n_type == NodeType.CACHE_WRITE:
                x = 330
                y = 580

            nodes_rf.append({
                "id": node_id,
                "type": "default" if n_type not in [NodeType.CACHE_CHECK, NodeType.GENERATE] else "input" if n_type == NodeType.CACHE_CHECK else "output",
                "data": {
                    "label": f"{node_id.replace('n_', '').upper()} ({status.upper()})"
                },
                "position": {"x": x, "y": y},
                "style": {
                    "background": "#111318",
                    "color": "#E8EAED",
                    "border": f"2px solid {color}",
                    "borderRadius": "6px",
                    "padding": "10px",
                    "boxShadow": f"0 0 10px {color}44" if status == "running" else "none"
                }
            })

            # Create edges matching dependencies
            for dep in node.dependencies:
                edges_rf.append({
                    "id": f"e-{dep}-{node_id}",
                    "source": dep,
                    "target": node_id,
                    "animated": status == "running",
                    "style": {
                        "stroke": color if status == "running" or status == "done" else "#3F444D",
                        "strokeWidth": 2
                    }
                })

        return {
            "nodes": nodes_rf,
            "edges": edges_rf
        }
