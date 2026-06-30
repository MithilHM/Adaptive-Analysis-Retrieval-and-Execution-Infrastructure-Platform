import uuid
from typing import List, Dict, Any

# 20 representative queries mapping to AARE-X QueryTypes
SAMPLE_QUERIES: List[Dict[str, Any]] = [
    # 1. FACTUAL
    {
        "query_text": "What is the primary key configuration for the user_activities log table?",
        "expected_type": "FACTUAL",
        "entities": ["user_activities"],
        "token_budget": 4000,
        "latency_budget_ms": 1000
    },
    {
        "query_text": "Retrieve the email and role attributes stored for the admin user.",
        "expected_type": "FACTUAL",
        "entities": ["admin", "email", "role"],
        "token_budget": 4000,
        "latency_budget_ms": 1000
    },
    # 2. COMPARATIVE
    {
        "query_text": "Compare the OAuth2 auth flow with the AWS Cognito claims validation process.",
        "expected_type": "COMPARATIVE",
        "entities": ["OAuth2", "AWS Cognito"],
        "token_budget": 8000,
        "latency_budget_ms": 2500
    },
    {
        "query_text": "What are the structural differences between Postgres IVFFlat index and OpenSearch dense index?",
        "expected_type": "COMPARATIVE",
        "entities": ["Postgres", "IVFFlat", "OpenSearch"],
        "token_budget": 8000,
        "latency_budget_ms": 2000
    },
    # 3. RESEARCH
    {
        "query_text": "Investigate best practices for managing JWKS public key expiration and token signature caching.",
        "expected_type": "RESEARCH",
        "entities": ["JWKS", "public key", "signature caching"],
        "token_budget": 16000,
        "latency_budget_ms": 5000
    },
    {
        "query_text": "Analyze the impact of Kafka consumer lag on real-time task allocation heuristics.",
        "expected_type": "RESEARCH",
        "entities": ["Kafka", "consumer lag", "heuristics"],
        "token_budget": 16000,
        "latency_budget_ms": 4000
    },
    # 4. SUMMARIZATION
    {
        "query_text": "Summarize the memory limit adjustments for container-4903 in node-a during the past week.",
        "expected_type": "SUMMARIZATION",
        "entities": ["container-4903", "node-a"],
        "token_budget": 8000,
        "latency_budget_ms": 3000
    },
    {
        "query_text": "Provide a summary of the Celery worker task error logs.",
        "expected_type": "SUMMARIZATION",
        "entities": ["Celery", "error logs"],
        "token_budget": 8000,
        "latency_budget_ms": 2000
    },
    # 5. ANALYTICAL
    {
        "query_text": "SELECT COUNT(*), region FROM user_activities WHERE duration > 300 GROUP BY region",
        "expected_type": "ANALYTICAL",
        "entities": ["user_activities", "duration", "region"],
        "token_budget": 8000,
        "latency_budget_ms": 2000
    },
    {
        "query_text": "Calculate the cache hit percentage ratio for query router decisions.",
        "expected_type": "ANALYTICAL",
        "entities": ["cache hit", "query router"],
        "token_budget": 6000,
        "latency_budget_ms": 1500
    },
    # 6. MULTI_HOP
    {
        "query_text": "Identify which user role has permission to write logs in the user_activities database.",
        "expected_type": "MULTI_HOP",
        "entities": ["user role", "user_activities"],
        "token_budget": 12000,
        "latency_budget_ms": 3000
    },
    {
        "query_text": "Find the pod monitoring container-4903 and list the node it resides on.",
        "expected_type": "MULTI_HOP",
        "entities": ["container-4903", "pod", "node"],
        "token_budget": 12000,
        "latency_budget_ms": 3500
    },
    # 7. TEMPORAL
    {
        "query_text": "Check all OOM anomalies that occurred on container-4903 between 10:00 and 11:00 UTC today.",
        "expected_type": "TEMPORAL",
        "entities": ["container-4903", "OOM anomalies", "10:00", "11:00"],
        "token_budget": 8000,
        "latency_budget_ms": 2500
    },
    {
        "query_text": "What was the system latency trend in the 30 minutes following the key rotation at 12:30?",
        "expected_type": "TEMPORAL",
        "entities": ["latency trend", "key rotation", "12:30"],
        "token_budget": 8000,
        "latency_budget_ms": 2000
    },
    # 8. CODE
    {
        "query_text": "Generate a python class for validating JWT claims signatures using jose library.",
        "expected_type": "CODE",
        "entities": ["python", "JWT claims", "jose"],
        "token_budget": 8000,
        "latency_budget_ms": 3000
    },
    {
        "query_text": "Show the bash commands needed to rollout the Kubernetes configmaps.",
        "expected_type": "CODE",
        "entities": ["bash", "Kubernetes", "configmaps"],
        "token_budget": 4000,
        "latency_budget_ms": 1000
    },
    # Additional generic queries
    {
        "query_text": "Check authorization scope verification details.",
        "expected_type": "FACTUAL",
        "entities": ["authorization", "scope"],
        "token_budget": 4000,
        "latency_budget_ms": 1000
    },
    {
        "query_text": "Analyze the relation mapping: User -> AWS Cognito -> JWKS",
        "expected_type": "RESEARCH",
        "entities": ["User", "AWS Cognito", "JWKS"],
        "token_budget": 16000,
        "latency_budget_ms": 4000
    },
    {
        "query_text": "SELECT duration, region FROM user_activities ORDER BY created_at DESC LIMIT 5",
        "expected_type": "ANALYTICAL",
        "entities": ["user_activities", "duration", "region"],
        "token_budget": 8000,
        "latency_budget_ms": 1500
    },
    {
        "query_text": "List Kubernetes services exposed as LoadBalancer.",
        "expected_type": "FACTUAL",
        "entities": ["Kubernetes", "LoadBalancer"],
        "token_budget": 4000,
        "latency_budget_ms": 1200
    }
]
