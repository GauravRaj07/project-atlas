# Level 2 Optimization Notes

## Hypothesis
The corridor failure occurred on the initial movement because the source approach used a direct joint move while obstacle-aware planning was only used for the destination approach. Route the source approach through the geometry-derived collision-aware planner as well.

## Baseline — saved before optimization
Command: `npm run benchmark -- --scenario baseline,obstacle_barrier,obstacle_pillar_shifted,obstacle_inner_block,efficiency_corridor,soak_test_fault --runs 2 --save-baseline`

- Runs: 12; successes: 10/12
- Aggregate average sim time: 9.3889 s
- Aggregate average joint movement: 12.1662 rad
- Aggregate average path length: 2.5218 m
- Aggregate average command count: 8
- Total collisions: 2; violations: 0
- `efficiency_corridor`: 0/2 successes, 2 collisions

## After source-approach route planning
- Runs: 12; successes: 12/12
- Aggregate average sim time: 11.8024 s
- Aggregate average joint movement: 14.7757 rad
- Aggregate average path length: 2.87 m
- Aggregate average command count: 11.33
- Total collisions: 0; violations: 0
- All six scenarios: 2/2 successes.

## Trade-off and interpretation
The change improves reliability from 10/12 to 12/12 and removes both corridor collisions. It adds route-planning waypoints and command overhead. The raw aggregate averages are higher after the change, so no cycle-time or motion-efficiency improvement is claimed. The benchmark's displayed `Vs Base` percentages appear inconsistent with the raw aggregate averages and should be checked before reporting them as improvements.

## Safety
No collision checks were disabled. No scenario-specific waypoints were added. `speedScale` remains below 1.0. No files under `packages/` or `scenarios/public/` were intentionally modified.
