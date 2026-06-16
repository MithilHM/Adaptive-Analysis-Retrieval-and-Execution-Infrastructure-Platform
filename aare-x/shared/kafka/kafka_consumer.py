import os
import asyncio
from typing import Callable, Any, Optional
from kafka import KafkaConsumer
import orjson
from shared.utils.logging import get_logger

logger = get_logger("kafka-consumer")

class BaseKafkaConsumer:
    def __init__(self, topic: str, service_name: str, bootstrap_servers: Optional[str] = None):
        self.topic = topic
        self.service_name = service_name
        self.servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        self.consumer = None
        self.active = False
        
        try:
            self.consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.servers,
                group_id=f"{self.service_name}-group",
                value_deserializer=lambda v: orjson.loads(v),
                key_deserializer=lambda k: k.decode('utf-8') if k else None,
                enable_auto_commit=False, # manual offset commit
                auto_offset_reset='latest'
            )
            logger.info("Kafka Consumer initialized", topic=self.topic, group=f"{self.service_name}-group")
        except Exception as e:
            logger.error("Failed to initialize Kafka Consumer", topic=self.topic, error=str(e))
            self.consumer = None

    async def start(self, handler: Callable[[dict], Any]) -> None:
        if not self.consumer:
            logger.warning("No Kafka consumer connection. Operating in mock consumer loop.")
            self.active = True
            while self.active:
                await asyncio.sleep(1)
            return

        self.active = True
        loop = asyncio.get_event_loop()
        
        while self.active:
            try:
                # Poll messages in executor to not block event loop
                msg_pack = await loop.run_in_executor(
                    None,
                    self.consumer.poll,
                    1000 # timeout_ms
                )
                
                for tp, messages in msg_pack.items():
                    for msg in messages:
                        payload = msg.value
                        logger.info("Kafka message received", topic=msg.topic, partition=msg.partition, offset=msg.offset)
                        
                        try:
                            # Invoke handler
                            if asyncio.iscoroutinefunction(handler):
                                await handler(payload)
                            else:
                                handler(payload)
                                
                            # Commit only on success
                            await loop.run_in_executor(
                                None,
                                self.consumer.commit
                            )
                        except Exception as e:
                            logger.error("Error processing or committing message", topic=msg.topic, offset=msg.offset, error=str(e))
                            
            except Exception as e:
                logger.error("Error in consumer poll loop", topic=self.topic, error=str(e))
                await asyncio.sleep(2)

    def stop(self) -> None:
        self.active = False
        if self.consumer:
            self.consumer.close()
            logger.info("Kafka Consumer stopped", topic=self.topic)
