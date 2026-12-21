# DVRとゲートの対応付け / Infer passes

[検出結果](gates.md)と同じ座標系の飛行軌跡から、機体が通過した可能性の高いゲート、順番、進行方向を求めます。入力は candidates.json と t,x,y,z のCSVです。対応する360度地図があれば、[HDZero生DVRから確認用CSVを作る](raw-dvr.md)こともできます。

## 1. 軌跡を準備 / Registered track

Use an existing trajectory in **Kit metres, Y up**. Time must strictly increase in seconds relative to the video. The point represents the camera. A phone walking the survey route is not the flight. Check scale, handedness, timing and at least three recognizable landmarks. Avoid trajectories corrected using the gates under test.

If the DVR has already been registered with SfM, convert its COLMAP images.bin. Choose one coordinate option.

```sh
python dvr_path.py private/sparse/0/images.bin --prefix dvr --transform private/world-to-kit.json --out private/flight.csv
python dvr_path.py build/joint/data/sparse/0/images.bin --prefix take002 --fps 60 --same-scene build/gates/candidates.json --out private/flight2.csv
```

- --transform accepts a JSON array of four rows of four numbers, applying a proper similarity to a column [x,y,z,1] from the registered camera world into the detector frame. Determine this from independent control points or camera matches. The PLY transform alone cannot register a separate DVR survey.
- --same-scene is only for the same uncentred Kit Spirula survey with --frame spirula and positive scale. COLMAP (X,Y,Z) becomes (-sX, sZ-ground, sY). An arbitrary PLY may have different axes. Verify the transform before proceeding.
- Prefix selects the camera folder. Names fNNN_tMILLISECONDS.jpg contain timestamps. Numeric stems require the exact recording --fps and original zero-based frame numbers. Use --offset in seconds if the frame timestamps need shifting. For variable frame rate supply a CSV with actual timestamps. The converter preserves gaps and does not reject bad poses.

## 2. 通過候補の推定 / Inference

```sh
python infer.py build/gates/candidates.json --path private/flight.csv --out build/single
python infer.py build/gates/candidates.json --lap private/flight.csv 3.2 45.7 --lap private/flight.csv 45.7 88.0 --lap private/other.csv 10 52 --out build/consensus
```

1本の時系列をそのまま扱う場合は --path を使います。複数周を1周に集約するには、同じ計時地点を起点にした各周の開始秒・終了秒を --lap で指定します。終了時刻ちょうどの通過は次の周に入ります。異なるCSVには別々のファイル名を付けます。同じ周を複製して票を増やさないでください。

For each candidate plane, a sign change brackets a crossing. The interpolated point must lie between posts and within the assumed height. A touch that returns to the same side does not count. The candidate sign is turned into a signed normal. The previous and next camera positions, frame shape and measurement noise affect the estimate.

By default exclude gaps over 0.16 s, jumps over 40 m/s, grazing angles (absolute normal component below 0.60), normal speeds below 0.7 m/s and points within 0.18 m of the nominal edge. Inspect evidence before adjusting --max-gap, --max-speed, --min-cosine or --edge. Margin is relative to nominal frame spacing, not a physical clearance measurement.

For multiple laps each signed pass needs support in at least two laps by default. Set --min-laps explicitly for more support. Repeated passages in the same direction are numbered within each lap. A missed repeat can change that numbering. Relative order is voted on using shared laps, with stronger precedence edges first. Cycles and disagreements are flagged. For incomparable pairs, fractional lap times suggest a display order only. Verify uncertain_order, conflicting_order, both_directions_seen, cycle, repeat and single_observation in the footage. A single flight retains chronological order. Angled, stacked, missed and horizontal openings need special care. The output may be incomplete even with no flags.

### 上下通過の照合

縦に通過する正方形の枠がある場合は detect.py に `--horizontal` を加え、同じ infer.py の手順で照合します。真上・真下の撮影では背景が消え、隣の枠への誤測位が起きます。`opposite_gap_conflict` は反対向きの通過が複数周で欠測に重なり、方向の決定を保留した印です。前後のゲート、枠の段数、上昇・下降を映像で確認してください。欠測区間を直線でつないで通過の根拠にすることはできません。

### VDGS用の軽量化は任意

標準部品で組む場合は元の点群で測定します。VDGS用の別コピーを作る場合は、検証済みのカメラ姿勢を元のPLY座標に戻して [Course Splat](https://github.com/fumimatsu/course-splat-oss) に渡せます。[9列の例](https://github.com/fumimatsu/course-splat-oss/blob/main/examples/path.csv) はカメラ位置・注視点・上方向です。位置だけの flight.csv ではロールやカメラチルトが分かりません。複数ライン、スタート台、上下通過とコース外側の視点を含め、支柱・裏面の欠落を確認してください。

## 3. 映像確認 / Local review

Open index.html. Pick a pass, then the observation and matching local MP4. Files stay in the browser. Replay ±1 s seeks around the inferred time. A positive offset adds seconds to the CSV time. An MPEG-TS recording may need a browser-compatible local copy with the same time origin. If the loaded clip changes, verify the offset again. Use Reverse, Move up/down and Exclude as needed. Other crossings lists excluded or weak events for inspection and manual insertion. Save before closing. Only confirmed passes are exported.

- route.json contains proposals, evidence, clip labels and gap intervals. Times in the per-pass map use zero-based lap indices. evidence.csv uses one-based lap numbers. Unmatched IDs can include genuine openings. Never count a long straight segment through lost tracking as evidence.
- reviewed-passes.json contains geometry and direction with timestamps. To generate an editable [course.json](format.md) starter with unique pass IDs and a checklist (`draft-notes.md`), run:

```sh
python course.py draft private/reviewed-passes.json --opening 2.5 2.5 --out build/draft
```

  Replace the provisional opening dimensions and `start` position with measured values, then run `course.py build` before accepting. It is not a playable track until verified.
- Keep outputs private. The HTML embeds event times, geometry and trajectory labels but no video. Local editing is lost on reload.
