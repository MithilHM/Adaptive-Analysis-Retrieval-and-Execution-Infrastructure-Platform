import os
import uuid
import asyncio
from typing import Any, Dict, Optional
from kafka import KafkaProducer
import orjson

class SharedKafkaProducer:
    _instance: Optional['SharedKafkaProducer'] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(SharedKafkaProducer, cls).__new__(cls)
            cls._instance._producer = None
        return cls._instance

    def __init__(self, bootstrap_servers: Optional[str] = None):
        if self._producer is not None:
            return
        servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        try:
            self._producer = KafkaProducer(
                bootstrap_servers=servers,
                value_serializer=lambda v: orjson.dumps(v),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                acks='all',
                retries=3
            )
            print("Kafka Producer connected successfully.")
        except Exception as e:
            print(f"Failed to initialize Kafka Producer: {e}. Running in mockup mode.")
            self._producer = None

    async def publish(self, topic: str, message: Dict[str, Any], key: Optional[str] = None) -> None:
        event_id = str(uuid.uuid4())
        payload = {
            "event_id": event_id,
            "schema_version": "1.0",
            "service_name": os.getenv("OTEL_SERVICE_NAME", "api-gateway"),
            "data": message
        }
        
        if self._producer:
            # Run the synchronous send in an executor thread
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                self._send_sync,
                topic,
                payload,
                key
            )
        else:
            print(f"[MOCK KAFKA] Published to '{topic}': {payload}")

    def _send_sync(self, topic: str, payload: Dict[str, Any], key: Optional[str]):
        future = self._producer.send(topic, value=payload, key=key)
        # Block until message is sent or timeout
        future.get(timeout=5)

    def close(self):
        if self._producer:
            self._producer.close()
            self._producer = None
            SharedKafkaProducer._instance = None
