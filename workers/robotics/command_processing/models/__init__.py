from enum import Enum
from typing import List, Annotated, Dict, Optional
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    """Types of actions the robot can perform."""
    MOVE = "move"
    GRAB = "grab"
    RELEASE = "release"
    ROTATE = "rotate"
    STOP = "stop"


class Direction(str, Enum):
    """Directions for movement or rotation."""
    FORWARD = "forward"
    BACKWARD = "backward"
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


class ObjectType(str, Enum):
    """Types of objects the robot can interact with."""
    BOX = "box"
    PACKAGE = "package"
    TOOL = "tool"
    CONTAINER = "container"
    PALLET = "pallet"
    ITEM = "item"
    UNSPECIFIED = "unspecified"


class Location(str, Enum):
    """Common locations in a warehouse."""
    HANGAR = "hangar"
    STORAGE = "storage"
    SHELF = "shelf"
    LOADING_DOCK = "loading_dock"
    WORKSTATION = "workstation"
    CONVEYOR = "conveyor"
    UNSPECIFIED = "unspecified"


class RobotAction(BaseModel):
    """A single action for the robot to perform."""
    action_type: ActionType = Field(..., description="Type of action to perform")
    direction: Optional[Direction] = Field(None, description="Direction of movement or rotation")
    object_type: Optional[ObjectType] = Field(None, description="Type of object to interact with")
    source_location: Optional[Location] = Field(None, description="Source location")
    target_location: Optional[Location] = Field(None, description="Target location")
    distance: Optional[float] = Field(None, description="Distance in meters")
    degrees: Optional[float] = Field(None, description="Degrees to rotate")
    object_identifier: Optional[str] = Field(None, description="Specific identifier for the object")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "action_type": "move",
                "direction": "forward",
                "distance": 2.5
            }
        }
    }


class RobotCommandSequence(BaseModel):
    """A sequence of actions for the robot to execute."""
    actions: List[RobotAction] = Field(..., description="List of actions to perform in sequence")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "actions": [
                    {
                        "action_type": "move",
                        "direction": "forward",
                        "distance": 5.0
                    },
                    {
                        "action_type": "grab",
                        "object_type": "box"
                    }
                ]
            }
        }
    }


class RobotCommandResult(BaseModel):
    """Result of processing a natural language command into robot actions."""
    command_sequence: RobotCommandSequence = Field(..., description="Sequence of robot actions")
    original_text: str = Field(..., description="Original natural language command")
    confidence: Annotated[
        float, Field(ge=0.0, le=1.0, description="Confidence score for the interpretation")
    ]
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "command_sequence": {
                    "actions": [
                        {
                            "action_type": "move",
                            "direction": "forward",
                            "target_location": "hangar",
                            "distance": 10.0
                        },
                        {
                            "action_type": "grab",
                            "object_type": "box"
                        },
                        {
                            "action_type": "move",
                            "direction": "backward",
                            "target_location": "storage",
                            "distance": 15.0
                        }
                    ]
                },
                "original_text": "Get the box from the hangar and bring it to storage",
                "confidence": 0.92
            }
        }
    }


class RobotCommandResultFormatted(BaseModel):
    """Formatted result including token usage and cost information."""
    command_result: RobotCommandResult = Field(..., description="Robot command processing result")
    token_usage: Dict[str, int]
    cost: float 