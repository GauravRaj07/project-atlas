import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "sdk" / "python"))

from atlas_client import AtlasClient


def check(result, action):
    if not result or not result.get("ok"):
        raise RuntimeError(
            f"{action} failed: {result.get('code')} - {result.get('message')}"
        )
    return result.get("data")


def move(client, position, yaw, mode="linear"):
    pose = client.create_top_down_pose(position, yaw)
    return check(
        client.move_to_pose(pose, {"mode": mode, "speedScale": 0.45}),
        f"Move to {position}"
    )


def get_solutions(client, pose, seed):
    result = check(
        client.solve_ik(pose, {"seedJoints": seed}),
        "Solve IK"
    )
    solutions = result.get("allSolutions", [])
    if not solutions and result.get("joints"):
        solutions = [{"joints": result["joints"]}]
    return solutions


def plan_detour(client, start_joints, waypoints, yaw):
    planned = []
    seed = start_joints

    for position in waypoints:
        pose = client.create_top_down_pose(position, yaw)
        ik_result = client.solve_ik(pose, {"seedJoints": seed})

        if not ik_result or not ik_result.get("ok"):
            code = ik_result.get("code") if ik_result else "NO RESPONSE"
            print(f"[DIAG] IK rejected waypoint={position}, code={code}")
            return None

        result = ik_result.get("data", {})
        solutions = result.get("allSolutions", [])

        if not solutions and result.get("joints"):
            solutions = [{"joints": result["joints"]}]

        if not solutions:
            print(f"[DIAG] No IK solutions for waypoint={position}")
            return None

        candidates = []

        for solution in solutions:
            joints = solution["joints"]
            collision_result = client.check_collision({
                "fromJoints": seed,
                "toJoints": joints
            })

            if not collision_result or not collision_result.get("ok"):
                print(f"[DIAG] Collision check API failed at {position}")
                continue

            swept = collision_result.get("data", {})

            if not swept.get("colliding"):
                candidates.append(solution)
            else:
                print(
                    f"[DIAG] Collision waypoint={position}, "
                    f"firstCollision={swept.get('firstCollision')}, "
                    f"minClearance={swept.get('minClearance')}"
                )

        if not candidates:
            print(
                f"[DIAG] All IK branches rejected at waypoint={position}; "
                f"solutions={len(solutions)}"
            )
            return None

        candidates.sort(
            key=lambda s: s.get("distanceFromSeed", float("inf"))
        )
        chosen = candidates[0]
        planned.append(chosen["joints"])
        seed = chosen["joints"]

    return planned

def _obstacle_bounds(obstacle):
    """Conservative XY bounds for supported obstacle primitives."""
    p = obstacle.get("position", [0, 0, 0])
    if obstacle.get("type") == "box":
        size = obstacle.get("size", [0, 0, 0])
        return (p[0] - size[0] / 2, p[0] + size[0] / 2,
                p[1] - size[1] / 2, p[1] + size[1] / 2)
    if obstacle.get("type") == "cylinder":
        r = float(obstacle.get("radius", 0))
        return (p[0] - r, p[0] + r, p[1] - r, p[1] + r)
    return None


def _route_candidates(source, target, obstacles, workspace):
    """Generate 3-D route candidates from scanned geometry, not scenario IDs."""
    sx, sy, sz = source
    tx, ty, tz = target
    x_min = workspace.get("xMin", -0.75) + 0.06
    x_max = workspace.get("xMax", 0.85) - 0.06
    y_min = workspace.get("yMin", -0.80) + 0.06
    y_max = workspace.get("yMax", 0.80) - 0.06
    z_max = workspace.get("zMax", 1.15) - 0.12

    # Candidate clearances are derived from obstacle extents. The robot's swept
    # collision checker remains the final authority for every arm link/box.
    lanes = []
    for obs in obstacles:
        bounds = _obstacle_bounds(obs)
        if not bounds:
            continue
        ox0, ox1, oy0, oy1 = bounds
        for margin in (0.10, 0.16, 0.24, 0.32, 0.42, 0.54):
            lanes.extend([
                ("x", ox0 - margin), ("x", ox1 + margin),
                ("y", oy0 - margin), ("y", oy1 + margin),
            ])

    # Outer workspace lanes are useful when obstacles are near the robot base.
    lanes.extend([("y", y_min), ("y", y_max), ("x", x_min), ("x", x_max)])
    # Deduplicate and rank by rough TCP route length.
    seen = set()
    routes = []
    for axis, value in lanes:
        key = (axis, round(value, 4))
        if key in seen:
            continue
        seen.add(key)
        if axis == "x":
            value = min(x_max, max(x_min, value))
            if abs(value - sx) < 0.025 or abs(value - tx) < 0.025:
                continue
            points = [[value, sy, sz], [value, ty, tz], list(target)]
        else:
            value = min(y_max, max(y_min, value))
            if abs(value - sy) < 0.025 or abs(value - ty) < 0.025:
                continue
            points = [[sx, value, sz], [tx, value, tz], list(target)]
        distance = sum(
            sum((b[i] - a[i]) ** 2 for i in range(3)) ** 0.5
            for a, b in zip([source] + points[:-1], points)
        )
        routes.append((distance, points, f"{axis}={value:.3f}"))

    # Also try true 3-D routing above obstacle tops only when there is physical
    # clearance below the workspace ceiling. Include transition on both sides.
    max_top = max((float(o.get("position", [0, 0, 0])[2]) +
                   (float(o.get("height", 0)) / 2 if o.get("type") == "cylinder"
                    else float(o.get("size", [0, 0, 0])[2]) / 2)
                   for o in obstacles), default=0.0)
    overhead_z = max(sz, tz, max_top + 0.14)
    if overhead_z <= z_max:
        points = [[sx, sy, overhead_z], [tx, ty, overhead_z], list(target)]
        distance = sum(
            sum((b[i] - a[i]) ** 2 for i in range(3)) ** 0.5
            for a, b in zip([source] + points[:-1], points)
        )
        routes.append((distance, points, f"overhead-z={overhead_z:.3f}"))

    routes.sort(key=lambda item: item[0])
    return routes


def move_collision_aware(client, target, yaw, source, obstacles, workspace):
    current = check(client.get_joint_positions(), "Get current joints")
    if isinstance(current, dict):
        current = current.get("joints", current.get("positions"))
    if not isinstance(current, list) or len(current) != 6:
        raise RuntimeError(f"Unexpected joint state: {current}")

    failures = []
    for _, waypoints, label in _route_candidates(source, target, obstacles, workspace):
        route = plan_detour(client, current, waypoints, yaw)
        if route is None:
            failures.append(label)
            continue
        print(f"[PLANNER] Collision-free route selected via {label}")
        for joints in route:
            check(client.move_joints(joints, {"speedScale": 0.35}),
                  "Execute swept-collision-checked waypoint")
        return
    raise RuntimeError(
        "No collision-free 3D route found; rejected candidates: " + ", ".join(failures[:12])
    )

def run_mission(client):
    env = check(client.scan_environment(), "Environment scan")

    if not env.get("objects"):
        raise RuntimeError("No objects found")

    obj = next((item for item in env["objects"] if item.get("id") == "EM-01"), None)
    if obj is None:
        raise RuntimeError("EM-01 was not present in the scanned environment")
    object_id = obj["id"]

    measured = check(client.get_object_pose(object_id), "Object pose")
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
    print("[DEBUG OBSTACLES]", env.get("obstacles"))

    # PICK
    move_collision_aware(
        client,
        source_approach,
        yaw,
        source_approach,
        env.get("obstacles", []),
        env.get("workspace", {})
    )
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

    obstacles = env.get("obstacles", [])

    if obstacles:
        move_collision_aware(
            client,
            target_approach,
            target_yaw,
            source_approach,
            obstacles,
            env.get("workspace", {})
        )
    else:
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








