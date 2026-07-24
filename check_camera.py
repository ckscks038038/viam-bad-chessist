import asyncio
import os
import sys

from viam.components.camera import Camera
from viam.robot.client import RobotClient

from viam_config import load_viam_credentials


async def connect() -> RobotClient:
    load_viam_credentials()
    options = RobotClient.Options.with_api_key(
        api_key=os.environ["VIAM_API_KEY"],
        api_key_id=os.environ["VIAM_API_KEY_ID"],
    )
    return await RobotClient.at_address(
        os.getenv(
            "VIAM_MACHINE_ADDRESS",
            "robot5-main.ag9khwy6jn.viam.cloud",
        ),
        options,
    )


async def main() -> int:
    machine = await connect()
    try:
        camera_names = [
            resource.name
            for resource in machine.resource_names
            if resource.namespace == "rdk"
            and resource.type == "component"
            and resource.subtype == "camera"
        ]

        requested_name = os.getenv("VIAM_CAMERA_NAME")
        if requested_name:
            camera_names = [requested_name]

        if not camera_names:
            print("FAILED: No camera component was found in the machine config.")
            print("Available resources:")
            for resource in machine.resource_names:
                print(f"  {resource.namespace}:{resource.type}:{resource.subtype}/{resource.name}")
            return 1

        print(f"Camera component(s): {', '.join(camera_names)}")
        failures = 0

        for name in camera_names:
            try:
                camera = Camera.from_robot(machine, name)
                images, _ = await camera.get_images(timeout=10)

                if not images:
                    print(f"FAILED: {name!r} returned no images.")
                    failures += 1
                    continue

                image = images[0]
                print(
                    f"CONNECTED: {name!r} returned {len(images)} image(s); "
                    f"first image is {image.mime_type}, {len(image.data)} bytes."
                )
            except Exception as error:
                print(f"FAILED: Could not capture from {name!r}: {error!r}")
                failures += 1

        return 1 if failures else 0
    finally:
        await machine.close()


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyError as error:
        print(f"Missing environment variable: {error.args[0]}", file=sys.stderr)
        raise SystemExit(2)
    except RuntimeError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        raise SystemExit(2)
