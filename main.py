import asyncio
import time

from core.config import settings
from workers.base.worker import Worker
from logger.logger_config import logger
import signal

from workers.di import get_robot_command_processing_worker


class GracefulExit(SystemExit):
    pass


def handle_shutdown(signum, frame):
    raise GracefulExit()


WORKER_MAPPING = {
    settings.ExchangeType.ROBOT_COMMAND: get_robot_command_processing_worker,
}


def get_correct_worker(exchange_name: str) -> Worker:
    try:
        exchange_type = settings.ExchangeType(exchange_name)

        worker_factory = WORKER_MAPPING.get(exchange_type)
        if worker_factory is None:
            raise ValueError(f"No worker found for exchange type: {exchange_type}")

        return worker_factory()
    except ValueError as e:
        raise ValueError(
            f"Invalid exchange name: {exchange_name}. Valid values are: {[e.value for e in settings.ExchangeType]}"
        )


def create_worker() -> Worker:
    worker = get_correct_worker(
        exchange_name=settings.EXCHANGE_NAME,
    )
    return worker(
        exchange_name=settings.EXCHANGE_NAME,
        pending_queue_name=settings.PENDING_QUEUE_NAME,
    )


async def main(worker: Worker = None) -> None:
    worker = worker or create_worker()
    try:
        await worker.connect()
        await worker.run()
    finally:
        await worker.shutdown()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)

    retry_delay = 2
    while True:
        try:
            asyncio.run(main())
        except GracefulExit:
            logger.info("Received shutdown signal, exiting gracefully...")
            break
        except Exception as e:
            logger.error(f"An error occurred: {e}\n\nReconnecting")
            time.sleep(min(retry_delay, settings.MAX_RETRY_DELAY))
            if retry_delay < settings.MAX_RETRY_DELAY:
                retry_delay *= 2
        else:
            retry_delay = 2
