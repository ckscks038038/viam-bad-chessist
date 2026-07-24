#!/usr/bin/env python3

import asyncio
import json
import os
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE))

from viam.robot.client import RobotClient
from viam.services.vision import Vision

from viam_config import load_viam_credentials


async def connect() -> RobotClient:
    load_viam_credentials()
    options = RobotClient.Options.with_api_key(
        api_key=os.environ["VIAM_API_KEY"],
        api_key_id=os.environ["VIAM_API_KEY_ID"],
    )
    return await RobotClient.at_address(
        os.environ["VIAM_MACHINE_ADDRESS"],
        options,
    )


async def main() -> None:
    machine = await connect()
    try:
        service_name = os.getenv("VIAM_PIECE_FINDER_NAME", "piece-finder")
        piece_finder = Vision.from_robot(machine, service_name)
        result = await piece_finder.do_command(
            {"cmd": "diagnose", "samples": 0},
            timeout=90,
        )

        squares = result["squares"]
        occupied = [
            {
                "square": square["square"],
                "color": (
                    "white" if int(square["final_color"]) == 1 else "black"
                ),
            }
            for square in squares
            if int(square["final_color"]) != 0
        ]

        print(
            json.dumps(
                {
                    "squares_detected": len(squares),
                    "piece_count": len(occupied),
                    "occupied_squares": occupied,
                },
                indent=2,
            )
        )
    finally:
        await machine.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print(f"Scan failed: {error}", file=sys.stderr)
        raise SystemExit(1)
