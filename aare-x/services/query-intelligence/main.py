import time
import uuid
import os
import asyncio
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel
import orjson
import structlog

from shared.models.query_models import QueryIntent
from shared.utils.logging import configure_logging, get_logger
from shared.kafka.kafka_producer import SharedKafkaProducer
from classifiers.query_classifier import QueryClassifier
from classifiers.complexity_scorer import QueryComplexityScorer
from extractors.entity_extractor import EntityExtractor

# Setup logging
configure_logging("query-intelligence")
logger = get_logger("query-intelligence-main")

class ClassifyRequest(BaseModel):
    query_text: str
    query_id: str

# Globals for models loaded during lifespan
classifier = None
entity_extractor = None
complexity_scorer = None

# Background consumer state (query.submitted -> query.classified bridge)
consumer_thread_handle = None
consumer_active = True


def build_intent(query_id: uuid.UUID, query_text: str) -> QueryIntent:
    """Run classification + extraction + complexity scoring into a QueryIntent.
    Shared by the HTTP endpoint and the Kafka consumer bridge."""
    classified_type, confidence = classifier.classify_query_type(query_text)
    extraction = entity_extractor.extract(query_text)
    complexity = complexity_scorer.score(query_text, classified_type, len(extraction["entities"]))
    return QueryIntent(
        query_id=query_id,
        original_text=query_text,
        classified_type=classified_type,
        complexity=complexity,
        entities=extraction["entities"],
        domains=extraction["domains"],
        temporal_references=extraction["temporal_references"],
    )


def run_submitted_consumer(producer: SharedKafkaProducer):
    """Bridge: consume 'query.submitted' from the gateway, classify, and publish
    'query.classified' so the adaptive-planner can build a DAG. Runs in a thread."""
    global consumer_active
    from kafka import KafkaConsumer

    servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    logger.info("Starting background query.submitted consumer...", bootstrap_servers=servers)
    try:
        consumer = KafkaConsumer(
            "query.submitted",
            bootstrap_servers=servers,
            value_deserializer=lambda v: orjson.loads(v),
            group_id="query-intelligence-group",
            auto_offset_reset="latest",
        )
    except Exception as e:
        logger.error("Failed to connect query.submitted consumer", error=str(e))
        return

    while consumer_active:
        try:
            msg_pack = consumer.poll(timeout_ms=1000)
            for _tp, messages in msg_pack.items():
                for msg in messages:
                    data = msg.value.get("data", msg.value)
                    query_id = data.get("query_id")
                    query_text = data.get("query_text", "")
                    if not query_id or not query_text:
                        continue
                    try:
                        intent = build_intent(uuid.UUID(str(query_id)), query_text)
                        asyncio.run(producer.publish("query.classified", intent.model_dump(), key=str(query_id)))
                        logger.info("Bridged query.submitted -> query.classified",
                                    query_id=str(query_id), classified_type=intent.classified_type)
                    except Exception as e:
                        logger.error("Failed to classify submitted query", query_id=str(query_id), error=str(e))
        except Exception as e:
            logger.error("Error in query.submitted consumer loop", error=str(e))
            time.sleep(2)

    consumer.close()
    logger.info("query.submitted consumer thread stopped clean.")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global classifier, entity_extractor, complexity_scorer
    
    logger.info("Initializing Query Intelligence models...")
    start_time = time.time()
    
    # 1. Load Sentence-Transformers Classifier
    classifier = QueryClassifier()
    
    # 2. Load spaCy Entity Extractor
    entity_extractor = EntityExtractor()
    
    # 3. Scorer setup
    complexity_scorer = QueryComplexityScorer()
    
    # Initialize Kafka Producer
    kafka_producer = SharedKafkaProducer()
    app.state.kafka_producer = kafka_producer

    load_time = time.time() - start_time
    logger.info("Query Intelligence models loaded successfully.", load_time_seconds=round(load_time, 2))

    # Start the query.submitted -> query.classified bridge consumer
    global consumer_thread_handle, consumer_active
    consumer_active = True
    consumer_thread_handle = threading.Thread(
        target=run_submitted_consumer, args=(kafka_producer,), daemon=True
    )
    consumer_thread_handle.start()

    yield

    # Shutdown
    consumer_active = False
    if consumer_thread_handle:
        consumer_thread_handle.join(timeout=3)
    kafka_producer.close()
    logger.info("Query Intelligence service components shut down clean.")

app = FastAPI(
    title="AARE-X Query Intelligence",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/classify", response_model=QueryIntent)
@app.post("/api/v1/classify", response_model=QueryIntent)
async def classify_query(req: ClassifyRequest, request: Request):
    if classifier is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Models not fully initialized"
        )
        
    try:
        q_id = uuid.UUID(req.query_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid query_id format"
        )
        
    logger.info("classifying_query", query_id=req.query_id, query_text=req.query_text)
    
    # 1. Classify type
    classified_type, confidence = classifier.classify_query_type(req.query_text)
    
    # 2. Extract Entities
    extraction = entity_extractor.extract(req.query_text)
    entities = extraction["entities"]
    domains = extraction["domains"]
    temporal_references = extraction["temporal_references"]
    
    # 3. Score Complexity
    complexity = complexity_scorer.score(req.query_text, classified_type, len(entities))
    
    # 4. Construct QueryIntent Pydantic model
    intent = QueryIntent(
        query_id=q_id,
        original_text=req.query_text,
        classified_type=classified_type,
        complexity=complexity,
        entities=entities,
        domains=domains,
        temporal_references=temporal_references
    )
    
    # 5. Publish to Kafka "query.classified"
    producer: SharedKafkaProducer = request.app.state.kafka_producer
    await producer.publish("query.classified", intent.model_dump(), key=str(q_id))
    
    logger.info(
        "query_classification_complete",
        query_id=req.query_id,
        classified_type=classified_type,
        confidence=round(confidence, 4),
        complexity=complexity.model_dump()
    )
    
    return intent

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check(request: Request):
    producer: SharedKafkaProducer = request.app.state.kafka_producer
    
    is_kafka_healthy = (producer._producer is not None or os.getenv("DEV_MODE", "false").lower() == "true")
    is_models_healthy = (classifier is not None and entity_extractor is not None)
    
    status_str = "ok" if (is_kafka_healthy and is_models_healthy) else "unhealthy"
    
    return {
        "status": status_str,
        "checks": {
            "models_loaded": is_models_healthy,
            "kafka": "healthy" if is_kafka_healthy else "unhealthy"
        },
        "version": "2.0.0"
    }
