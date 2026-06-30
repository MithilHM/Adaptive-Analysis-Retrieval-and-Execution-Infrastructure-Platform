import os
from typing import List
from kafka.admin import KafkaAdminClient, NewTopic
from shared.utils.logging import get_logger

logger = get_logger("kafka-topic-admin")

TOPICS = [
    "query.submitted",
    "query.classified",
    "dag.created",
    "task.started",
    "task.completed",
    "task.failed.dlq",
    "verification.complete",
    "retrieval.retry",
    "generation.complete"
]

def create_all_topics(bootstrap_servers: str = None) -> None:
    servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    try:
        admin_client = KafkaAdminClient(
            bootstrap_servers=servers,
            client_id="aarex-topic-admin"
        )
    except Exception as e:
        logger.warning(f"Failed to connect KafkaAdminClient: {e}. Skipping topic creation in offline mode.")
        return

    try:
        existing_topics = admin_client.list_topics()
        new_topics = []
        for topic in TOPICS:
            if topic not in existing_topics:
                # 3 partitions, replication factor = 1 (suitable for dev setups)
                # Config retention: 7 days = 604,800,000 milliseconds
                new_topics.append(NewTopic(
                    name=topic,
                    num_partitions=3,
                    replication_factor=1,
                    topic_configs={"retention.ms": "604800000"}
                ))
        
        if new_topics:
            admin_client.create_topics(new_topics=new_topics, validate_only=False)
            logger.info("Successfully created topics", topics=[t.name for t in new_topics])
        else:
            logger.info("All Kafka topics already exist.")
    except Exception as e:
        logger.error("Error creating Kafka topics", error=str(e))
    finally:
        try:
            admin_client.close()
        except Exception:
            pass
