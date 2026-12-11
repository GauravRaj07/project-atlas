# Level 1 Engineering Questionnaire

## 1. Language & Routing Approach
I chose Python and used the provided `AtlasClient`. The controller scans the environment, selects `EM-01` by ID, reads the destination and workspace dynamically, and derives candidate outer-lane and overhead routes from the scanned obstacle bounds. Each waypoint is checked by `solve_ik` and `check_collision` for the full swept joint segment before it is executed; the simulator's swept checker includes links, gripper, and a held module.

## 2. Physical Limits & Swept Collisions
The most important rule was swept collision checking, because a clear TCP endpoint does not guarantee that the forearm, wrist, gripper, or carried module clears an obstacle during the movement. I therefore reject colliding IK branches and execute only the selected collision-checked joint sequence, keeping `speedScale` below 1.0 and approaching/releasing at the scanned object and destination heights.

## 3. Fault & Uncertainty Recovery
In `soak_test_fault`, the first `closeGripper()` returned `GRIPPER_SLIP_FAULT`; the controller opened the gripper, returned to the approach pose, retried the grasp, and then verified `holdingObjectId` with `inspectGripper()`. For bounded sensor uncertainty, it uses the measured object pose directly without adding an extra XY correction; the tested run placed the module 2.1 mm from the destination center, within the 25 mm tolerance.

## 4. Custom Scenario & Verification
I added `candidate/experiments/custom_offset_gate.json`, containing a central offset partition and an additional cylindrical safety post. The final custom scenario passed with zero collisions and zero constraint violations. A dense cluster of obstacles around the robot shoulder, or a narrow passage that blocks every candidate lane and the overhead route, could still defeat this candidate planner. I verified the actual run output and execution metrics with `npm run sim -- --scenario custom_offset_gate --seed 42`, rather than relying only on an AI-generated explanation.
