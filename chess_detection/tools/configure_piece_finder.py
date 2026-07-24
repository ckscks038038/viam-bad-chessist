import argparse
import asyncio
import copy
import os
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE))

from viam.app.viam_client import ViamClient
from viam.rpc.dial import DialOptions

from check_camera import connect
from viam_config import load_viam_credentials


MODULE = {
    "type": "registry",
    "name": "erh_viam-chess",
    "module_id": "erh:viam-chess",
    "version": "latest",
}

SERVICE = {
    "name": "piece-finder",
    "api": "rdk:service:vision",
    "model": "erh:viam-chess:piece-finder",
    "attributes": {"input": "camera"},
    "depends_on": ["camera"],
}


def upsert_named(items: list[dict], desired: dict) -> None:
    for index, item in enumerate(items):
        if item.get("name") == desired["name"]:
            items[index] = desired
            return
    items.append(desired)


async def configure(apply: bool) -> None:
    load_viam_credentials()

    machine = await connect()
    try:
        metadata = await machine.get_cloud_metadata()
    finally:
        await machine.close()

    options = DialOptions.with_api_key(
        os.environ["VIAM_API_KEY"],
        os.environ["VIAM_API_KEY_ID"],
    )
    client = await ViamClient.create_from_dial_options(options)
    try:
        part = await client.app_client.get_robot_part(metadata.machine_part_id)
        config = copy.deepcopy(part.robot_config)

        modules = config.setdefault("modules", [])
        services = config.setdefault("services", [])
        upsert_named(modules, MODULE)
        upsert_named(services, SERVICE)

        if not apply:
            print(
                "Dry run: would configure module 'erh:viam-chess' and "
                "vision service 'piece-finder' using camera 'camera'."
            )
            return

        await client.app_client.update_robot_part(
            robot_part_id=metadata.machine_part_id,
            name=part.name,
            robot_config=config,
        )
        print(
            "Applied: configured module 'erh:viam-chess' and "
            "vision service 'piece-finder' using camera 'camera'."
        )
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the change. Without this flag, perform a dry run.",
    )
    args = parser.parse_args()
    asyncio.run(configure(args.apply))


if __name__ == "__main__":
    main()
