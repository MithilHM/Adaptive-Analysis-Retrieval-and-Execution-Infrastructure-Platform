import os
import asyncio
from shared.kafka.kafka_consumer import BaseKafkaConsumer
from shared.db.connection import AsyncSessionLocal
from sqlalchemy import text
from shared.utils.logging import get_logger

logger = get_logger("dead-letter-handler")

class DeadLetterHandler:
    def __init__(self):
        self.consumer = BaseKafkaConsumer(
            topic="task.failed.dlq",
            service_name="dead-letter-handler"
        )

    async def start(self):
        logger.info("Starting DeadLetterHandler consumer...")
        await self.consumer.start(self.handle_failure)

    async def handle_failure(self, payload: dict):
        event_data = payload.get("data", payload)
        dag_id = event_data.get("dag_id")
        query_id = event_data.get("query_id")
        error_msg = event_data.get("error")
        timestamp = event_data.get("timestamp")

        logger.error(
            "Task execution failed and routed to DLQ",
            dag_id=str(dag_id),
            query_id=str(query_id),
            error=error_msg,
            timestamp=timestamp
        )

        # Log failure details to PostgreSQL
        async with AsyncSessionLocal() as session:
            try:
                # Idempotent/safety update to DAG status
                await session.execute(
                    text(
                        """
                        UPDATE execution_dags 
                        SET status = 'FAILED', completed_at = now()
                        WHERE id = :dag_id
                        """
                    ),
                    {"dag_id": dag_id}
                )
                
                # Optional: log to a dedicated dlq table if schema allows, or write task error details
                await session.execute(
                    text(
                        """
                        UPDATE execution_tasks
                        SET status = 'FAILED', error_msg = :error_msg, completed_at = now()
                        WHERE dag_id = :dag_id AND status IN ('PENDING', 'RUNNING')
                        """
                    ),
                    {"dag_id": dag_id, "error_msg": error_msg}
                )
                
                await session.commit()
                logger.info("Successfully updated failed DAG state in DB", dag_id=str(dag_id))
            except Exception as e:
                await session.rollback()
                logger.error("Failed to commit DLQ updates to Postgres", dag_id=str(dag_id), error=str(e))

    def stop(self):
        self.consumer.stop()
        logger.info("DeadLetterHandler consumer stopped.")
