
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

from atlas_client import AtlasClient


def check(result, action):
    if not result or not result.get("ok"):
        raise RuntimeError(
            f"{action} failed: "
            f"{result.get('code')} - {result.get('message')}"
        )
    return result.get("data")


def move(client, position, yaw, mode="linear"):
    pose = client.create_top_down_pose(position, yaw)
    return check(
        client.move_to_pose(
            pose, {"mode": mode, "speedScale": 0.45}
        ),
        f"Move to {position}"
    )


def run_mission(client):
    env = check(client.scan_environment(), "Environment scan")

    if not env.get("objects"):
        raise RuntimeError("No objects found")

    obj = env["objects"][0]
    object_id = obj["id"]

    measured = check(
        client.get_object_pose(object_id), "Object pose"
    )

    destination = env["destination"]

    source = list(measured["position"])
    target = list(destination["position"])

    yaw = float(measured.get("yaw", 0.0))
    target_yaw = float(destination.get("yaw", yaw))

    source_approach = [
        source[0], source[1], max(source[2] + 0.18, 0.24)
    ]

    target_approach = [
        target[0], target[1], max(target[2] + 0.18, 0.24)
    ]

    print("[MISSION] Scenario:", env.get("scenarioId"))
    print("[MISSION] Object:", object_id)

    # PICK
    move(client, source_approach, yaw, "joint")
    move(client, source, yaw, "linear")

    grasp = client.close_gripper()

    if not grasp.get("ok") and grasp.get("code") == "GRIPPER_SLIP_FAULT":
        print("[MISSION] Gripper slip. Retrying...")
        check(client.open_gripper(), "Open gripper")
        move(client, source_approach, yaw)
        move(client, source, yaw)
        grasp = client.close_gripper()

    check(grasp, "Close gripper")

    gripper = check(client.inspect_gripper(), "Inspect gripper")

    if gripper.get("holdingObjectId") != object_id:
        raise RuntimeError("Object was not picked successfully")

    # PLACE
    move(client, source_approach, yaw)
    move(client, target_approach, target_yaw, "joint")
    move(client, target, target_yaw, "linear")

    check(client.open_gripper(), "Release object")

    status = check(client.get_mission_status(), "Mission status")
    print("[MISSION] Final status:", status)

    if not status.get("success"):
        raise RuntimeError("Mission criteria not satisfied")


if __name__ == "__main__":
    with AtlasClient() as atlas:
        run_mission(atlas)
