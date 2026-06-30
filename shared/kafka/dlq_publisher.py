from datetime import datetime
from shared.kafka.kafka_producer import SharedKafkaProducer
from shared.utils.logging import get_logger

logger = get_logger("dlq-publisher")

class DLQPublisher:
    """Publishes failed messages/tasks to Dead Letter Queues."""
    
    def __init__(self, default_topic: str = "query.dlq"):
        self.producer = SharedKafkaProducer()
        self.default_topic = default_topic

    async def publish_poison_message(self, topic: str, error: Exception, payload: dict, key: str = None):
        dlq_topic = f"{topic}.dlq" if not topic.endswith(".dlq") else topic
        try:
            dlq_payload = {
                "original_payload": payload,
                "error": str(error),
                "timestamp": datetime.utcnow().isoformat(),
                "dlq_reason": "MAX_RETRIES_EXCEEDED"
            }
            await self.producer.publish(dlq_topic, dlq_payload, key=key)
            logger.info("Published to DLQ", topic=dlq_topic, key=key)
        except Exception as e:
            logger.error("Failed to publish to DLQ", error=str(e), original_error=str(error))

    async def publish_failed_dag(self, dag_id: str, query_id: str, error: Exception):
        try:
            payload = {
                "dag_id": dag_id,
                "query_id": query_id,
                "error": str(error),
                "timestamp": datetime.utcnow().isoformat()
            }
            await self.producer.publish("task.failed.dlq", payload, key=dag_id)
            logger.info("Published failed DAG to task.failed.dlq", dag_id=dag_id)
        except Exception as e:
            logger.error("Failed to publish DAG to DLQ", error=str(e), dag_id=dag_id)
