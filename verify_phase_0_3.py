import os
import sys
import uuid

# Add 'aare-x' directory to python path
sys.path.append(os.path.abspath('aare-x'))

print("--- 1. Testing imports from shared.models ---")
try:
    from shared.models import (
        QueryType,
        QueryComplexity,
        QueryRequest,
        QueryIntent,
        NodeType,
        DAGNode,
        ExecutionDAG,
        RetrievalType,
        RetrievedDocument,
        RetrievalResult,
        VerificationResult,
        TaskStatus,
        ExecutionTask
    )
    print("SUCCESS: All shared models imported successfully!")
except Exception as e:
    print(f"FAILED: Import error in shared models: {e}")
    sys.exit(1)

print("\n--- 2. Testing imports from shared.utils ---")
try:
    from shared.utils.cache import CacheClient
    from shared.utils.telemetry import setup_telemetry
    from shared.utils.logging import configure_logging, get_logger
    from shared.kafka.kafka_producer import SharedKafkaProducer
    print("SUCCESS: All shared utilities imported successfully!")
except Exception as e:
    print(f"FAILED: Import error in shared utilities: {e}")
    sys.exit(1)

print("\n--- 3. Downloading spaCy model if missing ---")
try:
    import spacy
    if not spacy.util.is_package("en_core_web_sm"):
        print("spaCy model 'en_core_web_sm' is missing, downloading...")
        import subprocess
        subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"], check=True)
    print("SUCCESS: spaCy model 'en_core_web_sm' is ready!")
except Exception as e:
    print(f"WARNING: spaCy setup failed: {e}")

print("\n--- 4. Initializing Query Intelligence Components ---")
try:
    # Set DEV_MODE env so that telemetry doesn't fail if jaeger is down
    os.environ["DEV_MODE"] = "true"
    
    sys.path.append(os.path.abspath('aare-x/services/query-intelligence'))
    
    from classifiers.query_classifier import QueryClassifier
    from classifiers.complexity_scorer import QueryComplexityScorer
    from extractors.entity_extractor import EntityExtractor

    print("Loading models...")
    classifier = QueryClassifier()
    extractor = EntityExtractor()
    scorer = QueryComplexityScorer()
    print("SUCCESS: Query Intelligence models loaded successfully!")
except Exception as e:
    print(f"FAILED: Query Intelligence components failed to load: {e}")
    sys.exit(1)

print("\n--- 5. Validating Classification Logic ---")
test_cases = [
    ("What is the capital of France?", QueryType.FACTUAL),
    ("Compare REST vs GraphQL in terms of latency and bandwidth", QueryType.COMPARATIVE),
    ("Write a Python function to parse JSON with nested lists", QueryType.CODE),
    ("Explain the latest advances in transformer architectures", QueryType.RESEARCH),
    ("What happened in AI in 2024?", QueryType.TEMPORAL)
]

correct = 0
for query, expected in test_cases:
    classified_type, confidence = classifier.classify_query_type(query)
    match = classified_type == expected
    if match:
        correct += 1
    print(f"Query: '{query}'")
    print(f"  Expected: {expected.value}")
    print(f"  Classified: {classified_type.value} (Confidence: {confidence:.4f})")
    print(f"  Match: {'[OK]' if match else '[FAIL]'}")

print(f"\nClassification accuracy: {correct}/{len(test_cases)} cases matched expected centroids.")

print("\n--- 6. Testing Entity Extraction and Complexity Scoring ---")
test_query = "Compare vector databases like Redis, OpenSearch, and Neo4j for RAG systems"
print(f"Query: '{test_query}'")

extraction = extractor.extract(test_query)
print(f"  Entities: {extraction['entities']}")
print(f"  Domains: {extraction['domains']}")
print(f"  Temporal References: {extraction['temporal_references']}")

classified_type, _ = classifier.classify_query_type(test_query)
complexity = scorer.score(test_query, classified_type, len(extraction['entities']))
print(f"  Complexity: {complexity.model_dump()}")

intent = QueryIntent(
    query_id=uuid.uuid4(),
    original_text=test_query,
    classified_type=classified_type,
    complexity=complexity,
    entities=extraction['entities'],
    domains=extraction['domains'],
    temporal_references=extraction['temporal_references']
)
print("SUCCESS: Created QueryIntent Pydantic object:")
print(intent.model_dump_json(indent=2))
