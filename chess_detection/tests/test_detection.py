import importlib.util
import math
from pathlib import Path

from viam.proto.common import Pose


MODULE_PATH = Path(__file__).parents[1] / "src" / "main.py"
SPEC = importlib.util.spec_from_file_location("chess_detection_main", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_summarize_squares() -> None:
    squares = [
        {
            "final_color": 1 if index < 4 else 0,
            "d3x": {
                "min_x": index,
                "max_x": index + 2,
                "min_y": 0,
                "max_y": 2,
                "board_plane_z": 400,
            },
        }
        for index in range(64)
    ]

    count, center = MODULE.summarize_squares(squares)

    assert count == 4
    assert center.x == 32.5
    assert center.y == 1
    assert center.z == 400


def test_transform_point_translation() -> None:
    result = MODULE.transform_point(
        Pose(x=10, y=20, z=30, o_x=0, o_y=0, o_z=1, theta=0),
        Pose(x=1, y=2, z=3),
    )

    assert (result.x, result.y, result.z) == (11, 22, 33)


def test_transform_point_rotation() -> None:
    result = MODULE.transform_point(
        Pose(o_x=0, o_y=0, o_z=1, theta=90),
        Pose(x=10, y=0, z=0),
    )

    assert math.isclose(result.x, 0, abs_tol=1e-9)
    assert math.isclose(result.y, 10, abs_tol=1e-9)
    assert math.isclose(result.z, 0, abs_tol=1e-9)
