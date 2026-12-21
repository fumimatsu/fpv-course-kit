---
name: reconstruct-fpv-course
description: Reconstruct and check an FPV drone race course from a 3DGS PLY, calibrated views, survey coordinates or DVR trajectory using FPV Course Kit. Use for VelociDrone layout preparation, gate direction, split-S and clearance reviews. ドローンレースのコース復元・ゲート測量・飛行ライン照合に使う。
---

# Restore the course the pilot actually flew

Work from the repository root. Read [the field workflow](../../../docs/field.md) and [input contract](../../../docs/format.md) as needed. Check Python, numpy and Pillow first. Run the README demo once in a fresh directory on an unfamiliar machine.

1. Inventory only relevant local files. Identify venue, recording date, matching lens pair, actual race layout and the desired deliverable. Check three ordered landmarks against the flight before relying on a sketch. Record which observations disagree. Ask only about missing facts that would change the result.
2. Keep a session folder under private/ with source filenames, evidence frames and timestamps, coordinate transform and decisions. If the only source is video, inspect representative frames locally where supported. With FFmpeg available, use the field guide's sample extraction. Check for a calibrated reconstruction or an available SfM tool. No calibration means no defensible metric triangulation. Offer a scale-free draft or request the missing baseline. Do not present a demo as a recovered venue.
3. Use plan.py for a Y-up cloud. Check a ground slice and an elevated slice. For calibrated views measure the same physical corners in two or more separated views. Run course.py measure. Check withheld landmarks, independent distances, residuals and frame handedness. Retain provisional scale labels until confirmed. Apply the transform only once to all sources.
4. Write course.json from the evidence. Fit clear openings, include a forward hint from travel, and encode special structures as separate planes and blocks. Use entry_count for one-time gates. Model the line above a split-S and the return through it individually. Review flag side from cockpit frames. Keep measured and inferred items distinguishable in a separate notes file.
5. Build first without decoration. Use --path only for a registered trajectory in the same metric frame. Inspect report.json and the HTML. Compare expected and observed events, including extra reverse crossings and close passes. If uncertain, inspect video before and after the event. Do not edit the expected order merely to get a pass. Compare before and after adding scenery.
6. Deliver paths to index.html, layout.json, report.json and notes, plus unresolved items, the checks performed and the next test for the pilot. Distinguish screening, simulation and actual flight. This kit stops before game import. Never rename JSON to .trk.

For a first trial use the synthetic data in examples/. For a new venue keep its coordinates and labels out of shared code.
