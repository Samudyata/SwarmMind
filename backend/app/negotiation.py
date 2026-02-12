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

INSTRUCTIONS:
1. Decide what to say to coordinate with your team
2. Choose an action based on your capabilities and the current situation
3. Be concise - this is robot-to-robot communication
4. If the goal seems complete, say so

Respond ONLY with valid JSON (no markdown):
{{
    "message": "Your brief message to teammates (1-2 sentences max)",
    "action": "move_to" | "pick" | "place" | "wait",
    "target": "item_id or zone_id or null"
}}

Actions you can take:
- "move_to": Move to an item or zone
- "pick": Pick up an item (must be at item location)
- "place": Place held item at current location
- "wait": Wait for other robots"""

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
        """Generate mock response for testing"""
        mock_messages = {
            "picker": [
                ("I'll grab the red cube first. Moving to it now.", "move_to", "red_cube"),
                ("Red cube acquired. Heading to packing station.", "move_to", "packing_station"),
                ("Placing red cube at packing station for Packer.", "place", "packing_station"),
            ],
            "packer": [
                ("Ready to receive items. Waiting at packing station.", "wait", None),
                ("Got the red cube. Packing it now.", "pick", "red_cube"),
                ("Red cube packed. Transport, it's ready for shipping.", "place", "packing_station"),
            ],
            "transport": [
                ("Standing by at shipping zone.", "wait", None),
                ("Moving to packing station to collect packed items.", "move_to", "packing_station"),
                ("Packed items collected. Delivering to shipping zone.", "move_to", "shipping_zone"),
            ]
        }

        round_idx = self.state.round_number % 3
        messages = mock_messages.get(robot.id, [("Working on it.", "wait", None)])
        msg_data = messages[min(round_idx, len(messages) - 1)]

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

        TABLE_HEIGHT = 0.25
        TABLE_TOP = 0.281  # Table surface + half cube height

        if action.action == ActionType.MOVE_TO:
            target = action.target
            # Get target position — robots move at table height
            if target in self.world.items:
                pos = self.world.items[target]["position"]
                robot.position = (pos[0], TABLE_HEIGHT, pos[2])
            elif target in self.world.zones:
                pos = self.world.zones[target]["position"]
                robot.position = (pos[0], TABLE_HEIGHT, pos[2])
            robot.status = RobotStatus.MOVING
            # Move held item with robot (above robot at table level)
            if robot.held_item and robot.held_item in self.world.items:
                self.world.items[robot.held_item]["position"] = [
                    robot.position[0],
                    TABLE_TOP + 0.1,  # Above robot on table
                    robot.position[2]
                ]

        elif action.action == ActionType.PICK:
            target = action.target
            if target in self.world.items:
                self.world.items[target]["status"] = "held"
                # Move item to robot's position (slightly above robot)
                self.world.items[target]["position"] = [
                    robot.position[0],
                    TABLE_TOP + 0.1,  # Above robot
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
                    # Move item to zone table surface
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
        """Check if the goal has been achieved"""
        # Check 1: Items in shipping zone
        shipping = self.world.zones.get("shipping_zone", {})
        items_shipped = len(shipping.get("items", []))
        total_items = len(self.world.items)

        if items_shipped >= total_items:
            return True

        # Check 2: Look for completion signals in recent messages
        if len(self.state.conversation) >= 3:
            recent_msgs = [m.text.lower() for m in self.state.conversation[-5:]]
            completion_signals = ["complete", "done", "finished", "all items", "goal achieved", "mission accomplished"]
            for msg in recent_msgs:
                if any(signal in msg for signal in completion_signals):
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
            await asyncio.sleep(0.5)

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
