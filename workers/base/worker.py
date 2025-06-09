import asyncio
import json
import logging
from abc import ABC, abstractmethod

from aio_pika import Message, connect_robust
from aio_pika.abc import AbstractIncomingMessage

from core.config import settings
from logger.logger_config import logger
from handlers.circuit_breaker import CircuitBreaker


class Worker(ABC):
    def __init__(
        self,
        exchange_name: str,
        pending_queue_name: str,
    ):
        self.exchange_name = exchange_name
        self.pending_queue_name = pending_queue_name
        self.connection = None
        self.channel = None
        self.exchange = None
        self.queue = None
        self.channel_lock = asyncio.Lock()
        self.shutdown_event = asyncio.Event()
        self.active_tasks = set()

        self.circuit_breaker = CircuitBreaker(
            threshold=settings.CIRCUIT_BREAKER_ERRORS_THRESHOLD,
            time_window=settings.CIRCUIT_BREAKER_TIME_WINDOW,
            cooldown_period=settings.CIRCUIT_BREAKER_COOLDOWN_PERIOD,
        )

    async def ensure_channel(self) -> None:
        """
        Ensures the channel is open and reconnects if it is closed.
        """
        if self.channel.is_closed:
            async with self.channel_lock:
                if self.channel.is_closed:
                    logger.warning("Channel is closed. Reconnecting...")
                    await self.connect()

    async def connect(self):
        self.connection = await connect_robust(url=settings.RABBITMQ_URL, retries=5)
        self.channel = await self.connection.channel()
        await self.channel.set_qos(prefetch_count=settings.RABBITMQ_PREFETCH_COUNT)
        self.exchange = self.channel.default_exchange
        await self.setup_queue()

    async def setup_queue(self):
        self.queue = await self.channel.declare_queue(
            f"{self.exchange_name}_{self.pending_queue_name}", durable=True
        )

    async def process_message(self, data: dict, reply_to: str):
        logger.info(f"{reply_to} - Processing")
        try:
            result = await self.process_data(data=data, reply_to=reply_to)
        except Exception as e:
            formatted = format(e)
            logger.error(f"Error processing data: {formatted} for reply_to: {reply_to}")
            raise e from e

        logger.debug(f"{reply_to} - Processing result was successful")

        body = json.dumps(result).encode("utf-8")
        logger.debug(f"{reply_to} - Result serialized to JSON.")

        await self.ensure_channel()
        await self.exchange.publish(Message(body=body), routing_key=reply_to)
        logger.info(f"{reply_to} - Finished processing")

    async def _handle_message_with_timeout(
        self, message: AbstractIncomingMessage
    ) -> None:
        """Process a message with timeout protection."""
        try:
            timeout = settings.MESSAGE_PROCESSING_TIMEOUT
            await asyncio.wait_for(self.handle_message(message), timeout)
        except asyncio.TimeoutError:
            logger.error(f"Message processing timed out after {timeout} seconds")
            raise
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            raise
    
    async def handle_message(self, message: AbstractIncomingMessage):
        """
        Handle message processing with circuit breaker
        """
        task = asyncio.current_task()
        self.active_tasks.add(task)

        try:
            logger.debug(f"Started processing message.")
            decoded_body = message.body.decode()
            logger.debug(f"Decoded message body")

            data = self.get_message_data(decoded_body)
            logger.debug(f"Message data extracted")

            required_fields = ["reply_to"]
            missing_fields = [field for field in required_fields if field not in data]
            if missing_fields:
                self._cleanup_failed_message(
                    message, f"Missing required fields: {missing_fields}"
                )

            reply_to = data.pop("reply_to")
            logger.debug(f"{reply_to} - Reply_to field found: {reply_to}")

            logger.info(f"{reply_to} - Started processing {reply_to}")

            if not self.circuit_breaker.should_allow_request():
                logger.warning(f"{reply_to} - Circuit breaker open - message requeued")
                await message.nack(requeue=True)
                return

            try:
                logger.debug(f"{reply_to} - Starting processing message")
                await self.process_message(data, reply_to=reply_to)
                await message.ack()
            except Exception as e:
                self.circuit_breaker.record_failure(error=e)
                formatted_error = format(e)

                if not self.circuit_breaker.should_allow_request():
                    logger.warning(
                        f"{reply_to} - Circuit breaker opened due to error - requeuing message"
                    )
                    await message.nack(requeue=True)
                else:
                    logger.warning(
                        f"{reply_to} - Exception occurred: {formatted_error}"
                    )
                    logging.warning(
                        f"{reply_to} - Processing error for message %r", message
                    )

                    try:
                        await self._cleanup_failed_message(
                            message, formatted_error, reply_to=reply_to
                        )
                        await message.ack()
                    except Exception as cleanup_error:
                        logger.error(
                            f"{reply_to} - Error during message cleanup: {cleanup_error}"
                        )
                        await message.ack()
        except Exception as e:
            logger.error(f"{reply_to} - Unexpected error in handle_message: {e}")
            try:
                await message.ack()
            except Exception:
                pass
        finally:
            self.active_tasks.remove(task)

    async def run(self):
        logger.info(f" [x] Awaiting requests for {self.queue.name}")
        async with self.queue.iterator() as qiterator:
            async for message in qiterator:
                if self.shutdown_event.is_set():
                    break

                if not self.circuit_breaker.should_allow_request():
                    logger.warning(f"Circuit breaker open - pausing for 5 seconds")
                    await message.nack(requeue=True)
                    await asyncio.sleep(5)
                    continue

                asyncio.create_task(self._handle_message_with_timeout(message))


    @abstractmethod
    async def process_data(self, data: dict, reply_to: str) -> dict:
        pass

    @staticmethod
    def get_message_data(body: str) -> dict:
        try:
            return json.loads(body)
        except json.JSONDecodeError as e:
            logger.error(f"Received message is not valid JSON: {body}")
            raise json.JSONDecodeError("Invalid JSON", body, 0) from e

    async def _cleanup_failed_message(
        self, message: AbstractIncomingMessage, error: str, reply_to: str = None
    ):
        """
        Clean up failed message - move to the same queue
        """
        try:
            await self.ensure_channel()
            await self.exchange.publish(
                Message(
                    body=message.body,
                    headers={"error": error},
                ),
                routing_key=reply_to,
            )
        except Exception as e:
            logger.error(f"Error during failed message cleanup: {e}")

    async def shutdown(self):
        """
        Gracefully shutdown the worker.
        """
        logger.info("Starting worker shutdown")
        self.shutdown_event.set()

        if self.active_tasks:
            logger.info(
                f"Waiting for {len(self.active_tasks)} active tasks to complete"
            )
            await asyncio.gather(*self.active_tasks, return_exceptions=True)

        if self.connection and not self.connection.is_closed:
            await self.close_connection()

        logger.info("Worker shutdown complete")

    async def close_connection(self):
        """Close connection and cleanup resources."""
        logger.info("Closing connection")
        if self.channel and not self.channel.is_closed:
            await self.channel.close()
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
