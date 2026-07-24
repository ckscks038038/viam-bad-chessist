import asyncio

from viam.robot.client import RobotClient
from viam.components.arm import Arm
from viam.components.switch import Switch
from viam.proto.common import Pose

POSES = {
    "pos1": {
        "x": 449.87140633205576,
        "y": -184.73260366851898,
        "z": 419.26934738175555,
        "oX": 0.23630411396038234,
        "oY": -0.14100856301391523,
        "oZ": -0.9613932342606478,
        "theta": -4.815959664854951,
    },
    "pos2": {
        "x": 484.7957410485102,
        "y": -249.37054793049845,
        "z": 358.7538084243613,
        "oX": 0.88362320055683,
        "oY": -0.4181143825678902,
        "oZ": -0.21069030003200723,
        "theta": 2.1242276503332747,
    },
    "random_1": {
        "x": 398.49817446847015,
        "y": 31.082946659669112,
        "z": 77.0656222695462,
        "oX": 0.948517274708215,
        "oY": 0.043946336748037836,
        "oZ": -0.3136617590120422,
        "theta": 3.177374121175168,
    },
    "random_2": {
        "x": 419.1273738975432,
        "y": -293.4064086295033,
        "z": 79.54445271399291,
        "oX": 0.9368155978362568,
        "oY": -0.1349934704733141,
        "oZ": -0.3227279017690708,
        "theta": -9.434096963577499,
    },
    "random_3": {
        "x": 585.2683931903101,
        "y": -16.224615173107374,
        "z": 79.87688021583813,
        "oX": 0.9268082633455591,
        "oY": 0.18468268231918372,
        "oZ": -0.32698432660569626,
        "theta": 3.976632632844224,
    },
    "random_4": {
        "x": 565.7246412033347,
        "y": -330.4739256948549,
        "z": 80.35970538408768,
        "oX": 0.890472899250636,
        "oY": -0.2852429675338795,
        "oZ": -0.3545341523360376,
        "theta": -4.8242421356357825,
    },
}

SEQUENCE = [
    ("pos1", 3),
    ("pos2", 2),
    ("pos1", 4),
    ("random_1", 0),
    ("random_2", 0),
    ("random_3", 0),
    ("random_4", 0),
]


async def connect():
    opts = RobotClient.Options.with_api_key(
        api_key='orb16b2oyu542jt8jtzd2w7hp8lwabvo',
        api_key_id='f91f941e-a43b-44b3-bfbf-2e7c0bf713b1'
    )

    return await RobotClient.at_address('robot5-main.ag9khwy6jn.viam.cloud', opts)


def pose_from_dict(d):
    return Pose(
        x=d["x"], y=d["y"], z=d["z"],
        o_x=d["oX"], o_y=d["oY"], o_z=d["oZ"],
        theta=d["theta"],
    )


async def main():
    async with await connect() as machine:
        print('Resources:')
        print(machine.resource_names)

        arm_names = [r.name for r in machine.resource_names if r.subtype == "arm"]
        if not arm_names:
            raise RuntimeError("No arm resource found on this machine")
        arm_name = arm_names[0]
        print(f"Using arm: {arm_name}")

        arm = Arm.from_robot(machine, arm_name)

        home = Switch.from_robot(machine, "home")
        print("Moving to home")
        await home.set_position(2)

        for key, hold_seconds in SEQUENCE:
            pose = pose_from_dict(POSES[key])
            print(f"Moving to {key}: {pose}")
            await arm.move_to_position(pose, timeout=60)
            print(f"Reached {key}")
            if hold_seconds:
                print(f"Holding for {hold_seconds}s")
                await asyncio.sleep(hold_seconds)

        print("Moving back to home")
        await home.set_position(2)


if __name__ == '__main__':
    asyncio.run(main())
