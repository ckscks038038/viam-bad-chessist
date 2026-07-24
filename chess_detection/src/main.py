#!/usr/bin/env python3

import asyncio
import math
from collections.abc import Mapping, Sequence
from typing import Any

from typing_extensions import Self
from viam.module.module import Module
from viam.module.types import Reconfigurable
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import Pose, ResourceName
from viam.resource.base import ResourceBase
from viam.resource.easy_resource import EasyResource
from viam.services.generic import Generic
from viam.services.motion import Motion
from viam.services.vision import Vision


MODEL = (
    "6d6c7293-bc67-43e4-9c8b-31c76aac27d3:"
    "chess-detection:detector"
)


def attribute_string(config: ComponentConfig, name: str, default: str) -> str:
    value = config.attributes.fields.get(name)
    return value.string_value if value and value.string_value else default


def summarize_squares(squares: Sequence[Mapping[str, Any]]) -> tuple[int, Pose]:
    if len(squares) != 64:
        raise RuntimeError(f"expected 64 detected squares, received {len(squares)}")

    occupied = sum(int(square["final_color"]) != 0 for square in squares)
    centers: list[tuple[float, float, float]] = []

    for square in squares:
        point_cloud = square["d3x"]
        centers.append(
            (
                (float(point_cloud["min_x"]) + float(point_cloud["max_x"])) / 2,
                (float(point_cloud["min_y"]) + float(point_cloud["max_y"])) / 2,
                float(point_cloud["board_plane_z"]),
            )
        )

    return occupied, Pose(
        x=sum(point[0] for point in centers) / 64,
        y=sum(point[1] for point in centers) / 64,
        z=sum(point[2] for point in centers) / 64,
        o_x=0,
        o_y=0,
        o_z=1,
        theta=0,
    )


def transform_point(camera_in_arm: Pose, point_in_camera: Pose) -> Pose:
    """Apply an orientation-vector pose to a point."""
    axis_length = math.sqrt(
        camera_in_arm.o_x**2
        + camera_in_arm.o_y**2
        + camera_in_arm.o_z**2
    )
    if axis_length == 0:
        axis = (0.0, 0.0, 1.0)
    else:
        axis = (
            camera_in_arm.o_x / axis_length,
            camera_in_arm.o_y / axis_length,
            camera_in_arm.o_z / axis_length,
        )

    angle = math.radians(camera_in_arm.theta)
    cosine = math.cos(angle)
    sine = math.sin(angle)
    x, y, z = point_in_camera.x, point_in_camera.y, point_in_camera.z
    ax, ay, az = axis

    dot = ax * x + ay * y + az * z
    cross = (ay * z - az * y, az * x - ax * z, ax * y - ay * x)
    rotated = (
        x * cosine + cross[0] * sine + ax * dot * (1 - cosine),
        y * cosine + cross[1] * sine + ay * dot * (1 - cosine),
        z * cosine + cross[2] * sine + az * dot * (1 - cosine),
    )

    return Pose(
        x=camera_in_arm.x + rotated[0],
        y=camera_in_arm.y + rotated[1],
        z=camera_in_arm.z + rotated[2],
        o_x=camera_in_arm.o_x,
        o_y=camera_in_arm.o_y,
        o_z=camera_in_arm.o_z,
        theta=camera_in_arm.theta,
    )


class ChessDetector(Generic, EasyResource, Reconfigurable):
    MODEL = MODEL

    piece_finder: Vision | None = None
    motion: Motion | None = None
    piece_finder_name = "piece-finder"
    motion_name = "builtin"
    camera_name = "camera"
    arm_name = "arm-1"

    @classmethod
    def new(
        cls,
        config: ComponentConfig,
        dependencies: Mapping[ResourceName, ResourceBase],
    ) -> Self:
        detector = cls(config.name)
        detector.reconfigure(config, dependencies)
        return detector

    @classmethod
    def validate_config(
        cls,
        config: ComponentConfig,
    ) -> tuple[Sequence[str], Sequence[str]]:
        piece_finder = attribute_string(config, "piece-finder", "piece-finder")
        motion = attribute_string(config, "motion", "builtin")
        camera = attribute_string(config, "camera", "camera")
        arm = attribute_string(config, "arm", "arm-1")
        return [piece_finder, motion, camera, arm], []

    def reconfigure(
        self,
        config: ComponentConfig,
        dependencies: Mapping[ResourceName, ResourceBase],
    ) -> None:
        self.piece_finder_name = attribute_string(
            config, "piece-finder", "piece-finder"
        )
        self.motion_name = attribute_string(config, "motion", "builtin")
        self.camera_name = attribute_string(config, "camera", "camera")
        self.arm_name = attribute_string(config, "arm", "arm-1")

        self.piece_finder = None
        self.motion = None
        for resource_name, dependency in dependencies.items():
            if resource_name.name == self.piece_finder_name:
                self.piece_finder = dependency
            elif resource_name.name == self.motion_name:
                self.motion = dependency

        if not isinstance(self.piece_finder, Vision):
            raise RuntimeError(
                f"vision dependency {self.piece_finder_name!r} is unavailable"
            )
        if not isinstance(self.motion, Motion):
            raise RuntimeError(f"motion dependency {self.motion_name!r} is unavailable")

    async def do_command(
        self,
        command: Mapping[str, Any],
        *,
        timeout: float | None = None,
        **kwargs: Any,
    ) -> Mapping[str, Any]:
        if command.get("scan") is not True:
            raise ValueError('supported command: {"scan": true}')
        if self.piece_finder is None or self.motion is None:
            raise RuntimeError("detector dependencies are not configured")

        diagnosis = await self.piece_finder.do_command(
            {"cmd": "diagnose", "samples": 0},
            timeout=timeout or 60,
        )
        piece_count, board_in_camera = summarize_squares(diagnosis["squares"])

        camera_in_arm = await self.motion.get_pose(
            self.camera_name,
            self.arm_name,
            timeout=timeout or 15,
        )
        board_in_arm = transform_point(camera_in_arm.pose, board_in_camera)

        return {
            "board_relative_to_arm": {
                "reference_frame": self.arm_name,
                "x_mm": board_in_arm.x,
                "y_mm": board_in_arm.y,
                "z_mm": board_in_arm.z,
            },
            "piece_count": piece_count,
        }


if __name__ == "__main__":
    asyncio.run(Module.run_from_registry())
