"""
Robot Agents - Each robot is a Gemini-powered autonomous agent
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import json


class RobotStatus(str, Enum):
    IDLE = "idle"
    MOVING = "moving"
    PICKING = "picking"
    PLACING = "placing"
    WAITING = "waiting"


class ActionType(str, Enum):
    MOVE_TO = "move_to"
    PICK = "pick"
    PLACE = "place"
    WAIT = "wait"
    SPEAK = "speak"


@dataclass
class RobotAction:
    action: ActionType
    target: Optional[str] = None
    parameters: Dict = field(default_factory=dict)


@dataclass
class Message:
    robot_id: str
    text: str
    action: Optional[RobotAction] = None
    timestamp: float = 0.0


@dataclass
class RobotAgent:
    """An autonomous robot agent powered by Gemini"""
    id: str
    name: str
    role: str
    color: str
    capabilities: List[str]
    position: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    status: RobotStatus = RobotStatus.IDLE
    held_item: Optional[str] = None
    memory: List[Message] = field(default_factory=list)

    def get_context(self) -> str:
        """Get robot's current context for Gemini prompt"""
        return f"""Robot: {self.name} ({self.id})
Role: {self.role}
Capabilities: {', '.join(self.capabilities)}
Position: ({self.position[0]:.2f}, {self.position[1]:.2f}, {self.position[2]:.2f})
Status: {self.status.value}
Currently holding: {self.held_item or 'nothing'}"""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "color": self.color,
            "capabilities": self.capabilities,
            "position": list(self.position),
            "status": self.status.value,
            "held_item": self.held_item
        }


@dataclass
class WorldState:
    """Shared world state visible to all robots"""
    items: Dict[str, dict] = field(default_factory=dict)  # item_id -> {position, color, status}
    zones: Dict[str, dict] = field(default_factory=dict)  # zone_id -> {position, items}
    goal: str = ""
    goal_completed: bool = False

    def to_description(self) -> str:
        """Convert world state to natural language description"""
        lines = [f"Goal: {self.goal}", "", "Items in warehouse:"]
        for item_id, item in self.items.items():
            status = item.get('status', 'on_shelf')
            pos = item.get('position', (0, 0, 0))
            lines.append(f"  - {item_id}: {item.get('color', 'unknown')} at ({pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f}), status: {status}")

        lines.append("")
        lines.append("Target zones:")
        for zone_id, zone in self.zones.items():
            pos = zone.get('position', (0, 0, 0))
            items_in = zone.get('items', [])
            lines.append(f"  - {zone_id}: at ({pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f}), contains: {items_in or 'empty'}")

        return "\n".join(lines)


def create_robot_fleet() -> Dict[str, RobotAgent]:
    """Create the default fleet of 3 specialized robots"""
    # Robots start on the ground (y=0) IN FRONT of their respective tables (z=0.35)
    # Tables are at z=0 with depth ±0.21, so z=0.35 is clearly in front
    return {
        "picker": RobotAgent(
            id="picker",
            name="Picker",
            role="I pick items from shelves and hand them off to other robots. I'm fast and precise at grabbing things.",
            color="#ff6600",
            capabilities=["pick", "move", "handoff"],
            position=(0.2, 0.0, 0.35)
        ),
        "packer": RobotAgent(
            id="packer",
            name="Packer",
            role="I receive items and pack them for shipping. I can also pick items if needed. I'm good at organizing.",
            color="#3366ff",
            capabilities=["pick", "pack", "move", "receive"],
            position=(0.6, 0.0, 0.35)
        ),
        "transport": RobotAgent(
            id="transport",
            name="Transport",
            role="I move packed items to the shipping zone. I can carry multiple items. I'm strong but slower.",
            color="#33cc33",
            capabilities=["carry", "move", "deliver"],
            position=(1.0, 0.0, 0.35)
        )
    }


def create_initial_world_state() -> WorldState:
    """Create the initial warehouse world state
    Layout: 3 tables at x=0.2 (items), x=0.6 (packing), x=1.0 (shipping)
    Table height = 0.25, items sit on table top ~0.281
    """
    TABLE_TOP = 0.281  # 0.25 table + 0.015 thickness/2 + 0.016 half cube
    return WorldState(
        items={
            "red_cube": {"color": "red", "position": [0.15, TABLE_TOP, -0.1], "status": "on_shelf"},
            "blue_cube": {"color": "blue", "position": [0.20, TABLE_TOP, 0.0], "status": "on_shelf"},
            "green_cube": {"color": "green", "position": [0.25, TABLE_TOP, 0.1], "status": "on_shelf"},
        },
        zones={
            "packing_station": {"position": [0.6, 0.258, 0.0], "items": []},
            "shipping_zone": {"position": [1.0, 0.258, 0.0], "items": []},
        },
        goal=""
    )
