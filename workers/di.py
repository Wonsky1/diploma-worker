from workers.base.worker import Worker
from workers.robotics.command_processing.worker import RobotCommandProcessingWorker


def get_base_worker() -> Worker:
    return Worker

# ----------------------------- LLM Workers -----------------------------
def get_robot_command_processing_worker() -> Worker:
    return RobotCommandProcessingWorker
