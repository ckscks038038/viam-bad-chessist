import asyncio
import os

from viam.components.arm import Arm
from viam.proto.component.arm import JointPositions
from viam.robot.client import RobotClient

from viam_config import load_viam_credentials


async def connect():
    load_viam_credentials()
    opts = RobotClient.Options.with_api_key(
        api_key=os.environ["VIAM_API_KEY"],
        api_key_id=os.environ["VIAM_API_KEY_ID"],
    )
    return await RobotClient.at_address(
        os.getenv(
            "VIAM_MACHINE_ADDRESS",
            "robot5-main.ag9khwy6jn.viam.cloud",
        ),
        opts,
    )


async def main():
    async with await connect() as machine:
        arm = Arm.from_robot(
            machine,
            os.getenv("VIAM_ARM_NAME", "arm-1"),
        )

        current = await arm.get_joint_positions()
        current_angles = list(current.values)
        print(f"Current joint angles (degrees): {current_angles}")

        target_angles = current_angles.copy()
        target_angles[0] += 1.0
        print(f"Target joint angles (degrees):  {target_angles}")

        confirmation = input(
            "\nClear the arm's workspace and keep the emergency stop ready.\n"
            "Type MOVE to rotate joint 1 by +1 degree: "
        )
        if confirmation != "MOVE":
            print("Movement cancelled.")
            return

        try:
            await arm.move_to_joint_positions(JointPositions(values=target_angles))
            print("Movement complete.")
        except (Exception, KeyboardInterrupt):
            await arm.stop()
            raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except RuntimeError as error:
        print(f"Configuration error: {error}")
