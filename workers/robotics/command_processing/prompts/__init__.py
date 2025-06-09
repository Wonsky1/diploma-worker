from workers.robotics.command_processing.models import (
    ActionType, Direction, ObjectType, Location
)


def get_robot_command_prompt(text: str) -> str:
    """
    Generate a prompt for translating natural language text into structured robot commands.

    Args:
        text: The natural language command text

    Returns:
        A prompt string for the LLM to process into robot commands
    """
    action_types = ", ".join([action.value for action in ActionType])
    directions = ", ".join([direction.value for direction in Direction])
    object_types = ", ".join([obj.value for obj in ObjectType])
    locations = ", ".join([location.value for location in Location])

    return f"""
You are an AI translator for a warehouse robot. You analyze natural language commands and convert them into structured JSON actions the robot can execute.

COMMAND TO ANALYZE:
"{text}"

AVAILABLE OPTIONS:
- Action types: {action_types}
- Directions: {directions}
- Object types: {object_types}
- Locations: {locations}

TASK:
Break down the command into a sequence of basic robot actions.
Each action must include an action_type and may include other relevant fields (direction, distance, object_type, location, etc.).

Only return the JSON. No explanations. No additional text.
""" 