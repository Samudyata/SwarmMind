"""
Gemini AI Integration for Task Planning and Reasoning
"""

import os
import json
import uuid
from typing import List, Optional
from google import genai


class GeminiPlanner:
    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            self.client = genai.Client(api_key=api_key)
            self.model_id = "gemini-2.0-flash"
        else:
            self.client = None
            print("Warning: GEMINI_API_KEY not set, using mock planner")

    async def create_task_plan(
        self,
        task_description: str,
        objects: List[str],
        target_positions: Optional[dict] = None
    ) -> dict:
        """
        Use Gemini to break down a task into executable robot actions
        """
        task_id = str(uuid.uuid4())[:8]

        if not self.client:
            return self._mock_plan(task_id, task_description, objects)

        prompt = f"""You are a robotic task planner for a pick-and-place robot simulation.

Task: {task_description}
Available objects: {objects}
Available target zones: target_zone_0, target_zone_1, target_zone_2
Target positions: {target_positions or 'Use target_zone_0, target_zone_1, target_zone_2 in order'}

Create a precise execution plan. Return ONLY valid JSON (no markdown, no explanation):
{{
    "task_id": "{task_id}",
    "steps": [
        {{
            "step_id": 1,
            "action": "move_to",
            "target": "object_id",
            "parameters": {{"speed": 0.5}},
            "success_criteria": "description"
        }},
        {{
            "step_id": 2,
            "action": "pick",
            "target": "object_id",
            "parameters": {{"grip_force": 0.8}},
            "success_criteria": "description"
        }},
        {{
            "step_id": 3,
            "action": "place",
            "target": "target_zone_X",
            "parameters": {{"release_height": 0.05}},
            "success_criteria": "description"
        }}
    ],
    "failure_handling": {{
        "retry_count": 3,
        "fallback_strategy": "Return to home position and retry"
    }}
}}

Actions available: move_to, pick, place, wait
For each object: move_to it, pick it, then place it at a target zone."""

        try:
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=prompt
            )

            text = response.text
            # Extract JSON from response
            json_start = text.find('{')
            json_end = text.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                plan = json.loads(text[json_start:json_end])
                plan["task_id"] = task_id
                return plan
            else:
                return self._mock_plan(task_id, task_description, objects)

        except Exception as e:
            print(f"Gemini API error: {e}")
            return self._mock_plan(task_id, task_description, objects)

    def _mock_plan(self, task_id: str, task_description: str, objects: List[str]) -> dict:
        """Fallback mock plan for testing"""
        steps = []
        for i, obj in enumerate(objects):
            steps.extend([
                {
                    "step_id": i * 3 + 1,
                    "action": "move_to",
                    "target": obj,
                    "parameters": {"speed": 0.5},
                    "success_criteria": f"Gripper positioned above {obj}"
                },
                {
                    "step_id": i * 3 + 2,
                    "action": "pick",
                    "target": obj,
                    "parameters": {"grip_force": 0.8},
                    "success_criteria": f"{obj} securely grasped"
                },
                {
                    "step_id": i * 3 + 3,
                    "action": "place",
                    "target": f"target_zone_{i}",
                    "parameters": {"release_height": 0.05},
                    "success_criteria": f"{obj} placed in target zone"
                }
            ])

        return {
            "task_id": task_id,
            "steps": steps,
            "failure_handling": {
                "retry_count": 3,
                "fallback_strategy": "Return to home position and retry"
            }
        }

    async def analyze_failure(self, task_id: str, step_id: int, error: str) -> dict:
        """Use Gemini to analyze task failure and suggest recovery"""
        if not self.client:
            return {
                "analysis": "Mock analysis - retry recommended",
                "recovery_action": "retry",
                "adjustments": {}
            }

        prompt = f"""A robotic task failed. Analyze and suggest recovery.

Task ID: {task_id}
Failed Step: {step_id}
Error: {error}

Return ONLY valid JSON:
{{
    "analysis": "root cause analysis",
    "recovery_action": "retry",
    "adjustments": {{}}
}}"""

        try:
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=prompt
            )
            text = response.text
            json_start = text.find('{')
            json_end = text.rfind('}') + 1
            return json.loads(text[json_start:json_end])
        except:
            return {
                "analysis": "Unable to analyze",
                "recovery_action": "retry",
                "adjustments": {}
            }
