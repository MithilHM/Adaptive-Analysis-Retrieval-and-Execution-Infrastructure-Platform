from prometheus_client import Counter, Histogram, Gauge

# Histogram for measuring query latency and duration
aarex_query_duration_seconds = Histogram(
    "aarex_query_duration_seconds",
    "Time taken to resolve query in seconds",
    ["query_type", "status"]
)

# Histogram for retrieval source latency
aarex_retrieval_latency_seconds = Histogram(
    "aarex_retrieval_latency_seconds",
    "Time taken by retrieval sources",
    ["retrieval_type"]
)

# Counter for DAG nodes executed
aarex_dag_nodes_total = Counter(
    "aarex_dag_nodes_total",
    "Total number of DAG nodes processed",
    ["node_type", "status"]
)

# Counter for verification retries triggered
aarex_verification_retries_total = Counter(
    "aarex_verification_retries_total",
    "Total verification retries triggered",
    ["reason"]
)

# Counter for caching operations
aarex_cache_operations_total = Counter(
    "aarex_cache_operations_total",
    "Total cache checks and updates",
    ["operation", "result"]
)

# Counter for tracking LLM token count usage
aarex_token_usage_total = Counter(
    "aarex_token_usage_total",
    "Total token consumption count",
    ["stage"]
)

# Gauge for active workers online
aarex_active_workers = Gauge(
    "aarex_active_workers",
    "Current number of active worker nodes",
    ["worker_type"]
)
