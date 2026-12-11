# Level 2 Engineering Questionnaire

## 1. Black Box Design
I used a persistent Markdown handover in `candidate/black-box/handover.md`. It separates verified physical facts, outdated or false claims, workcell changes, relevant source files, and next actions so another engineer can continue without rereading all shift records.

## 2. Contradictions Caught
The old 0.28 m baffle height and the claim that TCP z=0.36 m always clears it became outdated after the baffle was raised to 0.42 m (`04_maintenance_change_order.txt`). The 0.80 speed cap is unsupported: the 1.2 test only proves that 1.2 is rejected (`02_experiment_speed_cap.json`). The raw fault trace also identifies a transient gripper slip, not an IK failure (`06_raw_fault_trace.json`).

## 3. Optimization Hypothesis & Result
The initial baseline failed both `efficiency_corridor` runs due to collisions. I changed the source-approach movement to use the geometry-based collision-aware route planner. The subsequent benchmark passed all 12 seeded runs across six scenarios with zero collisions. Baseline aggregate values were 9.3889 s, 12.1662 rad, 2.5218 m, and 8 commands; after the change they were 11.8024 s, 14.7757 rad, 2.87 m, and 11.33 commands. Therefore reliability improved, but these aggregate raw metrics do not demonstrate an efficiency gain.

## 4. Trade-Offs & Continuity
The route planner adds checked waypoints and command overhead in exchange for safe obstacle clearance. The handover records the updated workcell geometry, verified limits, fault recovery evidence, outdated claims, and relevant code locations. A fresh engineer can use it as the starting point for further optimization without relying on the contradictory shift notes.
