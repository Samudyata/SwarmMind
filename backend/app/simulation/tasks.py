"""
Task Management for Robotic Execution
"""

from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import uuid


@dataclass
class Task:
    task_id: str
    description: str
    objects: List[str]
    steps: List[dict]
    status: str = "pending"
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failure_handling: dict = field(default_factory=lambda: {"retry_count": 3})
    results: dict = field(default_factory=dict)


class TaskManager:
    """
    Central task management - system of record for all robotic tasks
    """

    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.task_history: List[str] = []

    def create_task(
        self,
        description: str,
        objects: List[str],
        steps: List[dict],
        failure_handling: Optional[dict] = None
    ) -> Task:
        """Create a new task"""
        task_id = str(uuid.uuid4())[:8]

        task = Task(
            task_id=task_id,
            description=description,
            objects=objects,
            steps=steps,
            failure_handling=failure_handling or {"retry_count": 3}
        )

        self.tasks[task_id] = task
        self.task_history.append(task_id)

        return task

    def get_task(self, task_id: str) -> Optional[dict]:
        """Retrieve a task by ID"""
        task = self.tasks.get(task_id)
        if task:
            return {
                "task_id": task.task_id,
                "description": task.description,
                "objects": task.objects,
                "steps": task.steps,
                "status": task.status,
                "failure_handling": task.failure_handling
            }
        return None

    def update_task_status(self, task_id: str, status: str):
        """Update task status"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.status = status

            if status == "executing":
                task.started_at = datetime.now()
            elif status in ["completed", "failed"]:
                task.completed_at = datetime.now()

    def save_task_results(self, task_id: str, results: dict):
        """Save task execution results"""
        if task_id in self.tasks:
            self.tasks[task_id].results = results

    def list_tasks(self, status: Optional[str] = None) -> List[dict]:
        """List all tasks, optionally filtered by status"""
        tasks = []
        for task in self.tasks.values():
            if status is None or task.status == status:
                tasks.append({
                    "task_id": task.task_id,
                    "description": task.description,
                    "status": task.status,
                    "created_at": task.created_at.isoformat()
                })
        return tasks

    def get_task_metrics(self, task_id: str) -> Optional[dict]:
        """Get metrics for a completed task"""
        task = self.tasks.get(task_id)
        if task and task.completed_at:
            duration = (task.completed_at - task.started_at).total_seconds() if task.started_at else 0
            return {
                "task_id": task_id,
                "total_steps": len(task.steps),
                "duration_seconds": duration,
                "results": task.results
            }
        return None


# Predefined task templates for common operations
TASK_TEMPLATES = {
    "sort_by_color": {
        "description": "Sort objects by color into designated zones",
        "default_objects": ["cube_red", "cube_blue", "cube_green"],
        "target_mapping": {
            "red": "target_zone_0",
            "blue": "target_zone_1",
            "green": "target_zone_2"
        }
    },
    "pick_and_place": {
        "description": "Pick objects and place them in target locations",
        "default_objects": ["cube_red"],
        "default_target": "target_zone_0"
    },
    "stack_objects": {
        "description": "Stack objects on top of each other",
        "default_objects": ["cube_red", "cube_blue", "cube_green"],
        "stack_location": [0.6, 0, 0.42]
    },
    "clear_workspace": {
        "description": "Move all objects to storage zone",
        "default_objects": ["all"],
        "storage_zone": "target_zone_2"
    }
}
