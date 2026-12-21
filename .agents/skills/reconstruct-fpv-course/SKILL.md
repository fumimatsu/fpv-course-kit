---
name: reconstruct-fpv-course
description: Install Spirula locally, train and assess 3DGS from phone or 360 video, or reconstruct an FPV course from PLY, survey and DVR. Use for VelociDrone layouts, gate direction and clearance reviews. スマホや360度映像の3DGS化・品質評価・コース復元に使う。
---

# Restore the course the pilot actually flew

For unregistered HDZero Nano 90 DVR, check [raw localization](../../../docs/raw-dvr.md) first. Confirm the dual-fisheye survey and pillarbox crop, mask and camera tilt. Present quality.json and omitted intervals with the review track. Never treat motion estimates as independent confirmation of a gate.
For DVR-guided gate selection read [the flight guide](../../../docs/dvr.md). Use dvr_path.py when registered poses exist and infer.py on aligned trajectories. Validate inferred passes against footage, paying attention to unsupported or conflicting pairs. Keep a separate uncorrected path for verification.
For vertical travel through a square frame, add --horizontal to detect.py. Check the plane height and neighbouring shafts. Review opposite_gap_conflict against the recording before assigning direction.

For independent takes use pipeline.py run --takes, never pair them as lenses. Check one joined model and per-take coverage. If the operator wants automatic gates, read [gate review](../../../docs/gates.md), verify scale and frame, run detect.py and deliver the interactive review page. Distinguish candidate frames from confirmed timing passes. Preserve unresolved candidates for the pilot.

Work from the repository root. Read [the field workflow](../../../docs/field.md) and [input contract](../../../docs/format.md) as needed. Check Python, numpy and Pillow first. Run the README demo once in a fresh directory on an unfamiliar machine.

1. Inventory only relevant local files. Identify venue, recording date, matching lens pair, actual race layout and the desired deliverable. Check three ordered landmarks against the flight before relying on a sketch. Record which observations disagree. Ask only about missing facts that would change the result.
2. For video follow [the shared CLI recipe](../../../docs/video.md). Use pipeline.py doctor, install if needed, inspect, then run a short smoke test. Read capture.jpg, registration.json, quality.json and review.jpg before scaling up. Report missing observations and projection or mask issues. Return a scale-free draft if no baseline exists. Keep evidence, commands and decisions in the private session. If the goal is 3DGS only, deliver the PLY, assessment and limitations here.
3. Use plan.py for a Y-up cloud. Check a ground slice and an elevated slice. For calibrated views measure the same physical corners in two or more separated views. Run course.py measure. Check withheld landmarks, independent distances, residuals and frame handedness. Retain provisional scale labels until confirmed. Apply the transform only once to all sources.
4. Write course.json from the evidence. Fit clear openings, include a forward hint from travel, and encode special structures as separate planes and blocks. Use entry_count for one-time gates. Model the line above a split-S and the return through it individually. Review flag side from cockpit frames. Keep measured and inferred items distinguishable in a separate notes file.
5. Build first without decoration. Use --path only for a registered trajectory in the same metric frame. Inspect report.json and the HTML. Compare expected and observed events, including extra reverse crossings and close passes. If uncertain, inspect video before and after the event. Do not edit the expected order merely to get a pass. Compare before and after adding scenery.
6. Deliver paths to index.html, layout.json, report.json and notes, plus unresolved items, the checks performed and the next test for the pilot. Distinguish screening, simulation and actual flight.
7. For a playable VelociDrone course read [stock parts and installation](../../../docs/veloci.md). Prefer a dual-fisheye 360 walk. Phone-only capture is experimental. Rehearse examples/skyloop.json first. Model separate timing planes, flag sides, foot positions and braces. Keep decoration outside flight clearance. Check the lap closure twice with and without scenery. Verify catalog, local profile and name with veloci.py check. Only after explicit local install authorization, close the game with the operator, install under a new name with private backup, run verify and check launch, approach and timing in Single Player. No auto-publication. Never rename JSON to .trk.

For a first trial use the synthetic data in examples/. For a new venue keep its coordinates and labels out of shared code.
