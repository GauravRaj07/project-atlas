# ATLAS-6R — Persistent Engineering Handover

## Verified facts and physical limits

- Tool offset: 0.14 m from wrist centre to TCP. Source: `01_shift_alpha_log.md`; verify against `packages/robot-model/index.js`.
- EM-01 height: 0.08 m. Carried-object OBB is included in collision checking. Source: `01_shift_alpha_log.md`; `packages/collision-engine/index.js`.
- Release more than 0.045 m above destination surface can trigger `UNSAFE_DROP_HEIGHT`. Source: `01_shift_alpha_log.md`; `packages/simulation-engine/index.js`.
- Current baffle height: 0.42 m. The earlier 0.28 m measurement is obsolete. Source: `04_maintenance_change_order.txt`.
- Destination station B shifted +40 mm in Y. Source: `04_maintenance_change_order.txt`.
- Sensor noise on unheld-object scans can reach 0.012 m. Source: `04_maintenance_change_order.txt`.
- Gripper grasp radius XY: 0.032 m. Source: `04_maintenance_change_order.txt`.
- IK branch continuity improves when previous joints are supplied as `seedJoints`; recorded pillar experiment reduced wrist flips to zero and joint movement by about 1.1 rad. Source: `03_experiment_ik_flip.md`.
- Transient first-attempt `GRIPPER_SLIP_FAULT` can recover by opening and retrying. Source: `06_raw_fault_trace.json`.

## Outdated, unsupported, or false claims

- OUTDATED: TCP z=0.36 m always clears the central baffle. The baffle was raised to 0.42 m. Sources: `01_shift_alpha_log.md`, `04_maintenance_change_order.txt`.
- UNSUPPORTED: speedScale must never exceed 0.80. The 1.2 test failed; it does not establish 0.80 as the maximum. Source: `02_experiment_speed_cap.json`. Simulator error reports valid range [0.05, 1.0].
- FALSE DIAGNOSIS: the recorded grasp failure was caused by IK inaccuracy. The raw trace identifies `GRIPPER_SLIP_FAULT`; retry succeeded with dXY=9.4 mm. Sources: `05_shift_beta_contradiction.md`, `06_raw_fault_trace.json`.

## Workcell changes

- Raised central baffle to 0.42 m.
- Shifted Processing Station B +40 mm in Y and recalibrated the optical tracker.
- Enabled bounded sensor noise for unheld object scans.
- Intermittent gripper slip requires explicit recovery.

## Relevant code

- `candidate/controller/mission_controller.py`: mission sequencing and collision-aware route planning.
- `packages/robot-model/index.js`: robot and tool geometry.
- `packages/collision-engine/index.js`: swept collision checks and carried-object geometry.
- `packages/kinematics/index.js`: IK branch selection and seed joints.
- `packages/simulation-engine/index.js`: simulator and release-height behavior.

## Next engineer actions

1. Preserve swept collision checks for every route.
2. Use measured environment geometry; never hardcode scenario-specific waypoints.
3. Maintain IK seed continuity.
4. Inspect gripper state and recover from transient slip.
5. Verify destination placement and release height.
6. Benchmark all six scenarios after every controller change.
7. Do not modify `packages/` or `scenarios/public/`.
