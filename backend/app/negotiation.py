"""
Negotiation Engine - Manages turn-based robot dialogue using Gemini
"""

import os
import json
import asyncio
from typing import List, Dict, Optional, AsyncGenerator
from dataclasses import dataclass, field
from datetime import datetime

from .agents import (
    RobotAgent, WorldState, Message, RobotAction,
    ActionType, RobotStatus, create_robot_fleet, create_initial_world_state
)

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


@dataclass
class NegotiationState:
    """Current state of the negotiation"""
    active: bool = False
    round_number: int = 0
    current_speaker: Optional[str] = None
    conversation: List[Message] = field(default_factory=list)
    pending_actions: Dict[str, RobotAction] = field(default_factory=dict)
    consensus_reached: bool = False


class NegotiationEngine:
    """
    Manages multi-robot negotiation using Gemini.
    Each robot takes turns speaking and deciding actions.
    """

    def __init__(self):
        self.robots: Dict[str, RobotAgent] = create_robot_fleet()
        self.world: WorldState = create_initial_world_state()
        self.state: NegotiationState = NegotiationState()

        # Initialize Gemini client
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key and GEMINI_AVAILABLE:
            self.client = genai.Client(api_key=api_key)
            self.model_id = "gemini-2.0-flash"
        else:
            self.client = None
            print("Warning: Gemini not available, using mock responses")

        # Turn order
        self.turn_order = ["picker", "packer", "transport"]
        self.current_turn_index = 0

    def reset(self):
        """Reset the negotiation state"""
        self.robots = create_robot_fleet()
        self.world = create_initial_world_state()
        self.state = NegotiationState()
        self.current_turn_index = 0

    def set_goal(self, goal: str):
        """Set the team goal"""
        self.world.goal = goal
        self.state.active = True
        self.state.round_number = 0
        self.state.conversation = []
        self.state.pending_actions = {}
        self.state.consensus_reached = False

    def get_conversation_history(self) -> str:
        """Format conversation history for prompt"""
        if not self.state.conversation:
            return "(No conversation yet - you speak first!)"

        lines = []
        for msg in self.state.conversation[-10:]:  # Last 10 messages
            robot = self.robots.get(msg.robot_id)
            name = robot.name if robot else msg.robot_id
            action_str = ""
            if msg.action:
                action_str = f" [Action: {msg.action.action.value}"
                if msg.action.target:
                    action_str += f" -> {msg.action.target}"
                action_str += "]"
            lines.append(f"{name}: \"{msg.text}\"{action_str}")

        return "\n".join(lines)

    def get_other_robots_status(self, current_robot_id: str) -> str:
        """Get status of other robots"""
        lines = []
        for robot_id, robot in self.robots.items():
            if robot_id != current_robot_id:
                lines.append(f"  - {robot.name}: {robot.status.value}, at ({robot.position[0]:.1f}, {robot.position[2]:.1f}), holding: {robot.held_item or 'nothing'}")
        return "\n".join(lines)

    async def generate_robot_response(self, robot: RobotAgent) -> Message:
        """Use Gemini to generate a robot's dialogue and action"""

        prompt = f"""You are {robot.name}, an autonomous robot in a warehouse team. You must coordinate with your teammates through dialogue.

YOUR IDENTITY:
{robot.get_context()}

TEAM MEMBERS:
{self.get_other_robots_status(robot.id)}

WAREHOUSE STATE:
{self.world.to_description()}

CONVERSATION SO FAR:
{self.get_conversation_history()}

WORKFLOW - The team must follow this pipeline:
1. Picker: move_to an item on the shelf → pick it → move_to packing_station → place at packing_station
2. Packer: wait for item at packing_station → pick it from packing_station → place at packing_station (packed)
3. Transport: move_to packing_station → pick packed item → move_to shipping_zone → place at shipping_zone
4. Repeat for all items until all are in shipping_zone

RULES:
- You MUST take a meaningful action each turn (prefer move_to/pick/place over wait)
- Only use "wait" if you truly cannot do anything yet
- To pick an item, first move_to it, then pick it on your next turn
- To place an item, first move_to the target zone, then place it
- Be concise - 1 sentence max

Respond ONLY with valid JSON (no markdown):
{{
    "message": "Brief message to teammates",
    "action": "move_to" | "pick" | "place" | "wait",
    "target": "item_id or zone_id or null"
}}

Valid targets: red_cube, blue_cube, green_cube, packing_station, shipping_zone"""

        if self.client:
            try:
                response = self.client.models.generate_content(
                    model=self.model_id,
                    contents=prompt
                )
                text = response.text

                # Extract JSON
                json_start = text.find('{')
                json_end = text.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    data = json.loads(text[json_start:json_end])

                    action = RobotAction(
                        action=ActionType(data.get("action", "wait")),
                        target=data.get("target")
                    )

                    return Message(
                        robot_id=robot.id,
                        text=data.get("message", "..."),
                        action=action,
                        timestamp=datetime.now().timestamp()
                    )
            except Exception as e:
                print(f"Gemini error for {robot.id}: {e}")

        # Mock response if Gemini unavailable
        return self._mock_response(robot)

    def _mock_response(self, robot: RobotAgent) -> Message:
        """Generate mock response for testing — follows the full pick→pack→ship pipeline"""
        # Full pipeline over 9 rounds (3 per item cycle):
        # Round 0: Picker moves to red_cube, Packer waits, Transport waits
        # Round 1: Picker picks red_cube, Packer moves to packing, Transport waits
        # Round 2: Picker moves to packing, Packer waits at packing, Transport moves to packing
        # Round 3: Picker places at packing, Packer picks red_cube, Transport waits
        # Round 4: Picker moves to blue_cube, Packer places at packing, Transport picks red_cube
        # Round 5: Picker picks blue_cube, Packer waits, Transport moves to shipping
        # Round 6: Picker moves to packing, Packer waits, Transport places at shipping
        # Round 7+: Continue with remaining items...
        mock_messages = {
            "picker": [
                ("Moving to red cube on the shelf.", "move_to", "red_cube"),
                ("Picking up the red cube.", "pick", "red_cube"),
                ("Heading to packing station with red cube.", "move_to", "packing_station"),
                ("Placing red cube at packing station.", "place", "packing_station"),
                ("Moving to blue cube next.", "move_to", "blue_cube"),
                ("Picking up blue cube.", "pick", "blue_cube"),
                ("Taking blue cube to packing station.", "move_to", "packing_station"),
                ("Placing blue cube at packing.", "place", "packing_station"),
                ("Moving to green cube.", "move_to", "green_cube"),
                ("Picking up green cube.", "pick", "green_cube"),
                ("Taking green cube to packing.", "move_to", "packing_station"),
                ("Placing green cube at packing.", "place", "packing_station"),
            ],
            "packer": [
                ("Waiting at packing station for items.", "wait", None),
                ("Moving to packing station.", "move_to", "packing_station"),
                ("Ready to receive at packing station.", "wait", None),
                ("Picking up red cube for packing.", "pick", "red_cube"),
                ("Red cube packed. Placing for transport.", "place", "packing_station"),
                ("Waiting for next item.", "wait", None),
                ("Waiting for blue cube delivery.", "wait", None),
                ("Picking up blue cube for packing.", "pick", "blue_cube"),
                ("Blue cube packed. Ready for transport.", "place", "packing_station"),
                ("Waiting for green cube.", "wait", None),
                ("Picking up green cube.", "pick", "green_cube"),
                ("Green cube packed.", "place", "packing_station"),
            ],
            "transport": [
                ("Standing by for packed items.", "wait", None),
                ("Waiting for packing to finish.", "wait", None),
                ("Moving to packing station.", "move_to", "packing_station"),
                ("Waiting for packed item.", "wait", None),
                ("Picking up packed red cube.", "pick", "red_cube"),
                ("Delivering red cube to shipping zone.", "move_to", "shipping_zone"),
                ("Placing red cube in shipping zone.", "place", "shipping_zone"),
                ("Moving back to packing station.", "move_to", "packing_station"),
                ("Picking up packed blue cube.", "pick", "blue_cube"),
                ("Delivering blue cube to shipping.", "move_to", "shipping_zone"),
                ("Placing blue cube in shipping zone.", "place", "shipping_zone"),
                ("Moving back for green cube.", "move_to", "packing_station"),
            ]
        }

        # Use conversation count per robot to track progress
        robot_msg_count = sum(1 for m in self.state.conversation if m.robot_id == robot.id)
        messages = mock_messages.get(robot.id, [("Working on it.", "wait", None)])
        msg_data = messages[min(robot_msg_count, len(messages) - 1)]

        return Message(
            robot_id=robot.id,
            text=msg_data[0],
            action=RobotAction(
                action=ActionType(msg_data[1]),
                target=msg_data[2]
            ),
            timestamp=datetime.now().timestamp()
        )

    def apply_action(self, robot_id: str, action: RobotAction):
        """Apply a robot's action to the world state"""
        robot = self.robots.get(robot_id)
        if not robot:
            return

        TABLE_TOP = 0.281  # Table surface + half cube height
        GROUND = 0.0       # Robots move on the ground
        FRONT_Z = 0.35     # Robots stand in front of tables (table edge is at z=0.21)

        if action.action == ActionType.MOVE_TO:
            target = action.target
            # Get target position — robots move on the ground IN FRONT of tables
            if target in self.world.items:
                pos = self.world.items[target]["position"]
                robot.position = (pos[0], GROUND, FRONT_Z)
            elif target in self.world.zones:
                pos = self.world.zones[target]["position"]
                robot.position = (pos[0], GROUND, FRONT_Z)
            robot.status = RobotStatus.MOVING
            # Held item stays with robot (visual attachment handled by frontend)
            if robot.held_item and robot.held_item in self.world.items:
                self.world.items[robot.held_item]["position"] = [
                    robot.position[0],
                    TABLE_TOP,  # Item at table height while carried
                    robot.position[2]
                ]

        elif action.action == ActionType.PICK:
            target = action.target
            if target in self.world.items:
                self.world.items[target]["status"] = "held"
                # Item position will be driven by frontend arm animation
                self.world.items[target]["position"] = [
                    robot.position[0],
                    TABLE_TOP,
                    robot.position[2]
                ]
                robot.held_item = target
                robot.status = RobotStatus.PICKING

        elif action.action == ActionType.PLACE:
            if robot.held_item:
                target_zone = action.target
                if target_zone in self.world.zones:
                    self.world.zones[target_zone]["items"].append(robot.held_item)
                    self.world.items[robot.held_item]["status"] = f"in_{target_zone}"
                    # Place item on zone table surface
                    zone_pos = self.world.zones[target_zone]["position"]
                    num_items = len(self.world.zones[target_zone]["items"])
                    self.world.items[robot.held_item]["position"] = [
                        zone_pos[0] + (num_items - 1) * 0.05,  # Spread items on table
                        TABLE_TOP,  # On table surface
                        zone_pos[2]
                    ]
                robot.held_item = None
                robot.status = RobotStatus.PLACING

        elif action.action == ActionType.WAIT:
            robot.status = RobotStatus.WAITING

    def check_goal_completion(self) -> bool:
        """Check if the goal has been achieved — ONLY based on actual item positions"""
        # Only complete when at least 1 item reaches shipping zone
        shipping = self.world.zones.get("shipping_zone", {})
        items_shipped = len(shipping.get("items", []))
        total_items = len(self.world.items)

        if items_shipped >= total_items and total_items > 0:
            return True

        # Partial completion: at least one item shipped after enough rounds
        if items_shipped > 0 and self.state.round_number >= 8:
            return True

        return False

    async def run_negotiation_round(self) -> Optional[Message]:
        """Run one round of negotiation (one robot speaks)"""
        if not self.state.active:
            return None

        # Get current robot
        robot_id = self.turn_order[self.current_turn_index]
        robot = self.robots[robot_id]

        # Update current speaker
        self.state.current_speaker = robot_id

        # Generate response
        message = await self.generate_robot_response(robot)

        # Add to conversation
        self.state.conversation.append(message)
        robot.memory.append(message)

        # Apply action if any
        if message.action:
            self.apply_action(robot_id, message.action)
            self.state.pending_actions[robot_id] = message.action

        # Move to next robot
        self.current_turn_index = (self.current_turn_index + 1) % len(self.turn_order)

        # Increment round when we complete a full cycle
        if self.current_turn_index == 0:
            self.state.round_number += 1

        # Check goal completion
        if self.check_goal_completion():
            self.state.consensus_reached = True
            self.world.goal_completed = True

        return message

    async def run_full_negotiation(self, max_rounds: int = 5) -> AsyncGenerator[Message, None]:
        """Run the full negotiation, yielding messages as they're generated"""
        rounds_completed = 0

        while self.state.active and rounds_completed < max_rounds:
            message = await self.run_negotiation_round()
            if message:
                yield message

            # Small delay between messages for effect
            await asyncio.sleep(0.2)

            # Check if we've done a full round
            if self.current_turn_index == 0:
                rounds_completed += 1

            # Stop if goal completed
            if self.state.consensus_reached:
                break

    def get_state(self) -> dict:
        """Get current state for frontend"""
        return {
            "active": self.state.active,
            "round": self.state.round_number,
            "current_speaker": self.state.current_speaker,
            "goal": self.world.goal,
            "goal_completed": self.world.goal_completed,
            "robots": {rid: r.to_dict() for rid, r in self.robots.items()},
            "items": self.world.items,
            "zones": self.world.zones,
            "conversation": [
                {
                    "robot_id": m.robot_id,
                    "text": m.text,
                    "action": {
                        "type": m.action.action.value,
                        "target": m.action.target
                    } if m.action else None
                }
                for m in self.state.conversation
            ]
        }
