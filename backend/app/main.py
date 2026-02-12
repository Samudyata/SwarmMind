"""
SwarmMind - Multi-Robot Negotiation Platform
Vultr-hosted Backend for Autonomous Robot Coordination
"""

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import asyncio
import json

from .negotiation import NegotiationEngine

app = FastAPI(
    title="SwarmMind",
    description="AI-powered multi-robot negotiation and coordination",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global negotiation engine
negotiation_engine = NegotiationEngine()
active_websockets: List[WebSocket] = []


class SwarmGoalRequest(BaseModel):
    goal: str


class SwarmState(BaseModel):
    active: bool
    round: int
    goal: str
    goal_completed: bool
    robots: dict
    items: dict
    zones: dict


@app.get("/")
async def root():
    return {
        "service": "SwarmMind",
        "version": "2.0.0",
        "description": "Multi-robot negotiation through LLM-powered dialogue",
        "track": "Track 3: Robotic Interaction and Task Execution",
        "backend": "Vultr Infrastructure"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "swarm_ready": True,
        "robots": list(negotiation_engine.robots.keys())
    }


@app.post("/swarm/start")
async def start_swarm(request: SwarmGoalRequest):
    """Start a new swarm negotiation with a goal"""
    negotiation_engine.reset()
    negotiation_engine.set_goal(request.goal)

    return {
        "status": "started",
        "goal": request.goal,
        "robots": [r.to_dict() for r in negotiation_engine.robots.values()],
        "message": "Swarm negotiation started. Connect to WebSocket for real-time updates."
    }


@app.post("/swarm/reset")
async def reset_swarm():
    """Reset the swarm to initial state"""
    negotiation_engine.reset()
    return {"status": "reset", "message": "Swarm reset to initial state"}


@app.get("/swarm/state")
async def get_swarm_state():
    """Get current swarm state"""
    return negotiation_engine.get_state()


@app.get("/swarm/robots")
async def list_robots():
    """List all robots in the swarm"""
    return {
        "robots": [r.to_dict() for r in negotiation_engine.robots.values()]
    }


@app.websocket("/ws/swarm")
async def swarm_websocket(websocket: WebSocket):
    """
    Real-time swarm negotiation WebSocket.
    Streams robot dialogue and state updates.
    """
    await websocket.accept()
    active_websockets.append(websocket)

    try:
        # Send initial state
        await websocket.send_json({
            "type": "state",
            "data": negotiation_engine.get_state()
        })

        # Wait for start command or run if already active
        while True:
            try:
                # Check for incoming messages (non-blocking with timeout)
                message = await asyncio.wait_for(
                    websocket.receive_json(),
                    timeout=0.1
                )

                if message.get("action") == "start":
                    goal = message.get("goal", "Move all items to shipping zone")
                    negotiation_engine.reset()
                    negotiation_engine.set_goal(goal)

                    # Send goal confirmation
                    await websocket.send_json({
                        "type": "goal_set",
                        "goal": goal
                    })

                    # Run negotiation
                    async for robot_message in negotiation_engine.run_full_negotiation(max_rounds=15):
                        # Send dialogue message
                        await websocket.send_json({
                            "type": "dialogue",
                            "robot_id": robot_message.robot_id,
                            "robot_name": negotiation_engine.robots[robot_message.robot_id].name,
                            "robot_color": negotiation_engine.robots[robot_message.robot_id].color,
                            "text": robot_message.text,
                            "action": {
                                "type": robot_message.action.action.value,
                                "target": robot_message.action.target
                            } if robot_message.action else None
                        })

                        # Send state update
                        await websocket.send_json({
                            "type": "state",
                            "data": negotiation_engine.get_state()
                        })

                        # Brief pause for visual effect
                        await asyncio.sleep(0.3)

                    # Send completion message
                    await websocket.send_json({
                        "type": "complete",
                        "goal_completed": negotiation_engine.world.goal_completed,
                        "rounds": negotiation_engine.state.round_number,
                        "total_messages": len(negotiation_engine.state.conversation)
                    })

                elif message.get("action") == "reset":
                    negotiation_engine.reset()
                    await websocket.send_json({
                        "type": "reset",
                        "data": negotiation_engine.get_state()
                    })

            except asyncio.TimeoutError:
                # No message received, continue loop
                continue

    except WebSocketDisconnect:
        active_websockets.remove(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        if websocket in active_websockets:
            active_websockets.remove(websocket)


# Keep legacy endpoints for backward compatibility
@app.get("/simulation/objects")
async def list_available_objects():
    """List objects available for simulation tasks"""
    return {
        "objects": [
            {"id": "red_cube", "type": "cube", "color": "red"},
            {"id": "blue_cube", "type": "cube", "color": "blue"},
            {"id": "green_cube", "type": "cube", "color": "green"},
        ],
        "zones": [
            {"id": "packing_station", "type": "station"},
            {"id": "shipping_zone", "type": "zone"},
        ],
        "robots": ["picker", "packer", "transport"]
    }
