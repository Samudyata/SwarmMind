"""
MuJoCo Robot Simulation for Pick-and-Place Tasks
"""

import mujoco
import numpy as np
import asyncio
import time
from typing import List, Dict, Optional
from dataclasses import dataclass, field
import os


@dataclass
class SimulationMetrics:
    """Track performance metrics for the simulation"""
    total_actions: int = 0
    successful_actions: int = 0
    failed_actions: int = 0
    total_time: float = 0.0
    objects_moved: int = 0
    retries: int = 0

    def success_rate(self) -> float:
        if self.total_actions == 0:
            return 0.0
        return self.successful_actions / self.total_actions

    def to_dict(self) -> dict:
        return {
            "total_actions": self.total_actions,
            "successful_actions": self.successful_actions,
            "failed_actions": self.failed_actions,
            "success_rate": f"{self.success_rate() * 100:.1f}%",
            "total_time": f"{self.total_time:.2f}s",
            "objects_moved": self.objects_moved,
            "retries": self.retries
        }


# MuJoCo XML model for robot arm and objects
ROBOT_XML = """
<mujoco model="pick_and_place">
  <compiler angle="radian"/>

  <option gravity="0 0 -9.81" timestep="0.002"/>

  <asset>
    <texture type="skybox" builtin="gradient" rgb1="0.3 0.5 0.7" rgb2="0 0 0" width="512" height="512"/>
    <texture name="texplane" type="2d" builtin="checker" rgb1="0.2 0.3 0.4" rgb2="0.1 0.15 0.2" width="512" height="512"/>
    <material name="matplane" texture="texplane" texrepeat="5 5" reflectance="0.3"/>
  </asset>

  <worldbody>
    <!-- Ground plane -->
    <geom name="floor" type="plane" size="2 2 0.1" material="matplane"/>

    <!-- Table -->
    <body name="table" pos="0.5 0 0.4">
      <geom type="box" size="0.4 0.6 0.02" rgba="0.5 0.4 0.3 1"/>
    </body>

    <!-- Robot Arm Base - positioned closer to workspace -->
    <body name="robot_base" pos="0.2 0 0.4">
      <geom type="cylinder" size="0.05 0.02" rgba="0.3 0.3 0.3 1"/>

      <!-- Link 1 -->
      <body name="link1" pos="0 0 0.02">
        <joint name="joint1" type="hinge" axis="0 0 1" range="-3.14 3.14"/>
        <geom type="capsule" fromto="0 0 0 0 0 0.2" size="0.03" rgba="0.8 0.3 0.1 1"/>

        <!-- Link 2 -->
        <body name="link2" pos="0 0 0.2">
          <joint name="joint2" type="hinge" axis="0 1 0" range="-2.0 2.0"/>
          <geom type="capsule" fromto="0 0 0 0.2 0 0" size="0.025" rgba="0.8 0.3 0.1 1"/>

          <!-- Link 3 -->
          <body name="link3" pos="0.2 0 0">
            <joint name="joint3" type="hinge" axis="0 1 0" range="-2.5 2.5"/>
            <geom type="capsule" fromto="0 0 0 0.15 0 0" size="0.02" rgba="0.8 0.3 0.1 1"/>

            <!-- End Effector / Gripper -->
            <body name="gripper" pos="0.15 0 0">
              <joint name="joint4" type="hinge" axis="0 0 1" range="-3.14 3.14"/>
              <geom type="box" size="0.02 0.03 0.01" rgba="0.2 0.2 0.2 1"/>

              <!-- Gripper fingers -->
              <body name="finger_left" pos="0 -0.025 0">
                <joint name="finger_left_joint" type="slide" axis="0 1 0" range="0 0.02"/>
                <geom type="box" size="0.01 0.005 0.02" rgba="0.5 0.5 0.5 1"/>
              </body>
              <body name="finger_right" pos="0 0.025 0">
                <joint name="finger_right_joint" type="slide" axis="0 -1 0" range="0 0.02"/>
                <geom type="box" size="0.01 0.005 0.02" rgba="0.5 0.5 0.5 1"/>
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>

    <!-- Objects for manipulation -->
    <body name="cube_red" pos="0.4 -0.2 0.45">
      <freejoint name="cube_red_joint"/>
      <geom type="box" size="0.02 0.02 0.02" rgba="1 0.2 0.2 1" mass="0.1"/>
    </body>

    <body name="cube_blue" pos="0.4 0 0.45">
      <freejoint name="cube_blue_joint"/>
      <geom type="box" size="0.02 0.02 0.02" rgba="0.2 0.4 1 1" mass="0.1"/>
    </body>

    <body name="cube_green" pos="0.4 0.2 0.45">
      <freejoint name="cube_green_joint"/>
      <geom type="box" size="0.02 0.02 0.02" rgba="0.2 0.9 0.3 1" mass="0.1"/>
    </body>

    <body name="sphere_yellow" pos="0.5 -0.1 0.45">
      <freejoint name="sphere_yellow_joint"/>
      <geom type="sphere" size="0.02" rgba="1 0.9 0.1 1" mass="0.1"/>
    </body>

    <body name="cylinder_orange" pos="0.5 0.1 0.45">
      <freejoint name="cylinder_orange_joint"/>
      <geom type="cylinder" size="0.015 0.02" rgba="1 0.5 0.1 1" mass="0.1"/>
    </body>

    <!-- Target zones (visual only) -->
    <body name="target_zone_0" pos="0.6 -0.3 0.42">
      <geom type="cylinder" size="0.05 0.002" rgba="0.5 0.5 0.5 0.5" contype="0" conaffinity="0"/>
    </body>
    <body name="target_zone_1" pos="0.6 0 0.42">
      <geom type="cylinder" size="0.05 0.002" rgba="0.5 0.5 0.5 0.5" contype="0" conaffinity="0"/>
    </body>
    <body name="target_zone_2" pos="0.6 0.3 0.42">
      <geom type="cylinder" size="0.05 0.002" rgba="0.5 0.5 0.5 0.5" contype="0" conaffinity="0"/>
    </body>
  </worldbody>

  <actuator>
    <motor name="motor1" joint="joint1" gear="50"/>
    <motor name="motor2" joint="joint2" gear="50"/>
    <motor name="motor3" joint="joint3" gear="50"/>
    <motor name="motor4" joint="joint4" gear="20"/>
    <motor name="motor_finger_left" joint="finger_left_joint" gear="10"/>
    <motor name="motor_finger_right" joint="finger_right_joint" gear="10"/>
  </actuator>
</mujoco>
"""


class RobotSimulation:
    """
    MuJoCo-based robot simulation for pick-and-place tasks
    """

    def __init__(self, render: bool = False):
        self.render = render
        self.model = mujoco.MjModel.from_xml_string(ROBOT_XML)
        self.data = mujoco.MjData(self.model)

        # Object name to body ID mapping
        self.objects = {
            "cube_red": self.model.body("cube_red").id,
            "cube_blue": self.model.body("cube_blue").id,
            "cube_green": self.model.body("cube_green").id,
            "sphere_yellow": self.model.body("sphere_yellow").id,
            "cylinder_orange": self.model.body("cylinder_orange").id,
        }

        self.target_zones = {
            "target_zone_0": np.array([0.6, -0.3, 0.45]),
            "target_zone_1": np.array([0.6, 0, 0.45]),
            "target_zone_2": np.array([0.6, 0.3, 0.45]),
        }

        # State tracking
        self.status = "initialized"
        self.progress = 0.0
        self.current_step = ""
        self.metrics = SimulationMetrics()
        self.start_time = None

        # Gripper state
        self.gripper_closed = False
        self.held_object = None

        # Initialize simulation
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)

        self.status = "ready"

    def get_object_position(self, obj_id: str) -> Optional[np.ndarray]:
        """Get current position of an object"""
        if obj_id in self.objects:
            body_id = self.objects[obj_id]
            return self.data.xpos[body_id].copy()
        elif obj_id in self.target_zones:
            return self.target_zones[obj_id].copy()
        return None

    def get_end_effector_position(self) -> np.ndarray:
        """Get current end effector position"""
        gripper_id = self.model.body("gripper").id
        return self.data.xpos[gripper_id].copy()

    def _step_simulation(self, steps: int = 100):
        """Step the simulation forward"""
        for _ in range(steps):
            mujoco.mj_step(self.model, self.data)

    def _compute_ik_control(self, target_pos: np.ndarray) -> np.ndarray:
        """Jacobian-based IK control towards target"""
        current_pos = self.get_end_effector_position()
        error = target_pos - current_pos

        # Use MuJoCo's built-in Jacobian computation for better IK
        jacp = np.zeros((3, self.model.nv))
        jacr = np.zeros((3, self.model.nv))

        gripper_id = self.model.body("gripper").id
        mujoco.mj_jacBody(self.model, self.data, jacp, jacr, gripper_id)

        # Compute joint velocities using pseudoinverse of Jacobian
        # J * dq = dx  =>  dq = J^+ * dx
        jacp_arm = jacp[:, :4]  # Only arm joints (not gripper fingers)

        # Damped least squares for stability
        damping = 0.1
        jjt = jacp_arm @ jacp_arm.T + damping * np.eye(3)
        dq = jacp_arm.T @ np.linalg.solve(jjt, error)

        # Scale and clip
        kp = 10.0
        ctrl = np.zeros(6)
        ctrl[:4] = np.clip(kp * dq, -1, 1)

        return ctrl

    def move_to(self, target_position: List[float], speed: float = 0.5) -> bool:
        """Move end effector to target position using optimized IK"""
        self.metrics.total_actions += 1

        try:
            target = np.array(target_position)

            # Use MuJoCo's built-in IK solver via mocap
            # For demo purposes, we'll use iterative Jacobian with good convergence
            tolerance = 0.1
            max_iterations = 200

            for iteration in range(max_iterations):
                # Forward kinematics update
                mujoco.mj_forward(self.model, self.data)

                current_pos = self.get_end_effector_position()
                error = target - current_pos
                distance = np.linalg.norm(error)

                if distance < tolerance:
                    self.metrics.successful_actions += 1
                    return True

                # Compute Jacobian
                jacp = np.zeros((3, self.model.nv))
                jacr = np.zeros((3, self.model.nv))
                gripper_id = self.model.body("gripper").id
                mujoco.mj_jacBody(self.model, self.data, jacp, jacr, gripper_id)

                # Use only arm joints (first 4)
                J = jacp[:, :4]

                # Damped least squares IK
                damping = 0.05
                JJT = J @ J.T + damping * np.eye(3)
                dq = J.T @ np.linalg.solve(JJT, error)

                # Apply joint position updates directly
                step_size = 0.3 * speed
                self.data.qpos[:4] += step_size * dq

                # Clip to joint limits
                for i in range(4):
                    jnt_range = self.model.jnt_range[i]
                    self.data.qpos[i] = np.clip(self.data.qpos[i], jnt_range[0], jnt_range[1])

                # Step physics
                self._step_simulation(2)

            # Final check - accept if reasonably close
            final_dist = np.linalg.norm(target - self.get_end_effector_position())
            if final_dist < tolerance * 2:
                self.metrics.successful_actions += 1
                return True

            self.metrics.failed_actions += 1
            return False

        except Exception as e:
            print(f"Move error: {e}")
            self.metrics.failed_actions += 1
            return False

    def pick(self, obj_id: str, grip_force: float = 0.8) -> bool:
        """Pick up an object"""
        self.metrics.total_actions += 1

        if obj_id not in self.objects:
            self.metrics.failed_actions += 1
            return False

        obj_pos = self.get_object_position(obj_id)
        if obj_pos is None:
            self.metrics.failed_actions += 1
            return False

        # Move above object
        above_pos = obj_pos.copy()
        above_pos[2] += 0.1
        self.move_to(above_pos.tolist())

        # Move down to object
        self.move_to(obj_pos.tolist())

        # Close gripper
        self.data.ctrl[4] = grip_force  # Left finger
        self.data.ctrl[5] = grip_force  # Right finger
        self._step_simulation(100)

        self.gripper_closed = True
        self.held_object = obj_id
        self.metrics.successful_actions += 1
        return True

    def place(self, target: str, release_height: float = 0.05) -> bool:
        """Place held object at target location"""
        self.metrics.total_actions += 1

        if self.held_object is None:
            self.metrics.failed_actions += 1
            return False

        target_pos = self.get_object_position(target)
        if target_pos is None:
            self.metrics.failed_actions += 1
            return False

        # Move above target
        above_pos = target_pos.copy()
        above_pos[2] += 0.15
        self.move_to(above_pos.tolist())

        # Move down
        place_pos = target_pos.copy()
        place_pos[2] += release_height
        self.move_to(place_pos.tolist())

        # Open gripper
        self.data.ctrl[4] = 0  # Left finger
        self.data.ctrl[5] = 0  # Right finger
        self._step_simulation(50)

        self.gripper_closed = False
        self.held_object = None
        self.metrics.successful_actions += 1
        self.metrics.objects_moved += 1
        return True

    async def execute_task(self, task: dict):
        """Execute a full task plan"""
        self.status = "executing"
        self.start_time = time.time()
        steps = task.get("steps", [])
        total_steps = len(steps)

        for i, step in enumerate(steps):
            self.current_step = f"Step {step['step_id']}: {step['action']} -> {step['target']}"
            self.progress = (i / total_steps) * 100

            action = step["action"]
            target = step["target"]
            params = step.get("parameters", {})

            success = False
            retries = 0
            max_retries = task.get("failure_handling", {}).get("retry_count", 3)

            while not success and retries < max_retries:
                if action == "move_to":
                    pos = self.get_object_position(target)
                    if pos is not None:
                        success = self.move_to(pos.tolist(), params.get("speed", 0.5))
                elif action == "pick":
                    success = self.pick(target, params.get("grip_force", 0.8))
                elif action == "place":
                    success = self.place(target, params.get("release_height", 0.05))
                elif action == "wait":
                    await asyncio.sleep(params.get("duration", 0.5))
                    success = True

                if not success:
                    retries += 1
                    self.metrics.retries += 1
                    await asyncio.sleep(0.1)

            await asyncio.sleep(0.05)  # Yield to event loop

        self.metrics.total_time = time.time() - self.start_time
        self.progress = 100.0
        self.status = "completed"
        self.current_step = "Task completed"

    def get_state(self) -> dict:
        """Get current simulation state for WebSocket updates"""
        joint_positions = {}
        for i in range(self.model.njnt):
            joint_name = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_JOINT, i)
            if joint_name:
                joint_positions[joint_name] = float(self.data.qpos[i])

        object_states = {}
        for obj_id, body_id in self.objects.items():
            pos = self.data.xpos[body_id]
            object_states[obj_id] = {
                "position": pos.tolist(),
            }

        return {
            "status": self.status,
            "progress": self.progress,
            "current_step": self.current_step,
            "end_effector_pos": self.get_end_effector_position().tolist(),
            "joint_positions": joint_positions,
            "objects": object_states,
            "gripper_closed": self.gripper_closed,
            "metrics": self.metrics.to_dict()
        }

    def get_metrics(self) -> dict:
        """Get performance metrics"""
        return self.metrics.to_dict()

    def reset(self):
        """Reset simulation to initial state"""
        mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)
        self.metrics = SimulationMetrics()
        self.status = "ready"
        self.progress = 0.0
        self.current_step = ""
        self.gripper_closed = False
        self.held_object = None

    def close(self):
        """Clean up simulation"""
        pass  # MuJoCo handles cleanup automatically
