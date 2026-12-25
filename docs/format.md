# Input and output contract · v1

Units after calibration are metres, seconds and degrees. XYZ, Y up. The default front is +Z, right +X. All examples are synthetic and use UTF-8. Each CLI run requires a **new** output folder.

## 1 · Optional point-cloud inspection
For a [trained model](existing.md) use existing.py first. Optional plan.py and detect.py parameters are shared, and both accept `--calibration calibration.json` exported from the existing.py survey page. The aligned coordinates are (x,y,z) for y-up, (x,-y,-z) for spirula and (x,z,-y) for z-up. Multiply by --meters-per-unit and then subtract --ground from the new Y. With calibration (`--calibration` or `--frame`/`--meters-per-unit`/`--ground`), bounds and clicks are in aligned metres. Without calibration they remain in source units.

```sh
python plan.py private/course.ply --bounds -55 55 -1 4 -50 50 --pixels 1600 --out build/map
```
Bounds are `xmin xmax ymin ymax zmin zmax` in the active coordinate frame (source units when no calibration options are supplied, or aligned metres when calibrated). Adjust them to your site. Requires a vertex-first binary little-endian PLY with x y z, float/double/uchar properties. Uses the highest point per pixel and SH DC, RGB or relative height. Skips opacity logits below −3. This is a sparse projection of centres. Holes do not prove clear air. Use a narrow ground band for lines and a second band for posts. The map has +Z at the top. Clicks in index.html list X,Z for manual copying until reload. map.json records scale and the upper-left pixel centre. Measure height independently.

## 2 · Optional calibration
See [survey.json](../examples/survey.json). Each point is either raw [x,y,z] or a dictionary of camera IDs to [u,v] observations. Use image fractions from top left, u right and v down. Cameras require position, forward and up in one Y-up frame. Use projection "360" for a levelled or pose-calibrated equirectangular panorama centred on forward. For rectified pinhole frames use "pinhole", horizontal field of view hfov in degrees, aspect width/height and centred principal point. Raw fisheyes require rectification. Two lenses with the same optical centre do not give usable parallax. Check poses and reprojections using extra views.

Run measure as in README. The first baseline point becomes zero, the second defines horizontal +Z. distance_m is the measured **horizontal** distance. points.json stores metric landmarks, source origin, rotation matrix, scale and the largest ray miss per triangulated point. For column vectors use world = scale × rotation × (source − origin). Apply this once to raw DVR positions too. For direction vectors only rotate. A small miss is no guarantee of scale or correct feature identity.

To fit gate A in a copy of [course.json](../examples/course.json), replace the entire A entry with the following. Four IDs go around the inside perimeter from bottom left, bottom right, top right to top left as seen on approach. The normal hints at the direction of travel in aligned coordinates.
```json
{"id":"A","kind":"arch","corners":["bl","br","tr","tl"],"normal":[0,0,1],"color":"cyan"}
```
```sh
python course.py build private/fit.json --points build/survey/points.json --path examples/flight.csv --out build/fit
```
The fit rejects a direction hint over roughly 60° from either normal and a corner residual above 5% of the smaller dimension. For irregular gates measure the usable rectangle and model other geometry with blocks. Never silently square up a leaning post.

## 3 · Layout
To start from `reviewed-gates.json` (from `detect.py`) or `reviewed-passes.json` (from `infer.py`), generate a starter project and checklist with `python course.py draft <reviewed.json> [--opening W H] --out build/draft`, then replace provisional start/opening values with measured data. Gates are timing planes by default. `--kind arch` or `--kind frame` adds a provisional visible frame around each opening, as VelociDrone requires at least one visible part. Repeated passes through one opening and horizontal shafts stay planes.

Unknown or missing keys stop the command with the item name, so a misspelled `entry_count` cannot silently change a lap. Prefix private remarks with an underscore, for example `"_note"`.

- version = 1. start.position is the launch grid pivot. start.forward is projected onto the horizontal plane. Optional start.grid_scale (0.01 to 1, default 1) uniformly shrinks only the stock launch grid (90) in the simulator export. Set the physical platform size separately in blocks. The grid itself is excluded from the preview and collision audit.
- gates in timing order. Each id is unique. center is the opening centre, opening is [clear width, clear height], normal points in the required direction, optional up defaults to [0,1,0]. Local right is up cross normal. The right-handed basis is orthonormalized. Alternatively use corners as above.
- kind is arch (posts and top), frame (four sides), plane (timing only), or flag (timing plane derived from a pole, see below). Frame members extend outside the opening. thickness defaults to 0.12 m. Colors are black white red orange yellow green cyan blue purple pink redpink lightblue darkgreen.
- entry_count defaults to 0. The first N gates are entry-only. The next gate starts and finishes the lap. Use at least two lap gates. The default check expects all gates followed by the lap start again. For a particular clip, expected can be an array of IDs listing **all physical crossings**, including repeats, entry and overpasses. This does not change the simulator gate flags. Choose this list from independent evidence.
- blocks are physical obstacles or scenery. Each has id, center, normal, optional up, size [width,height,depth], color. For a pole with a linked timing plane, use flags and a gate of kind flag. Preserve flight geometry when adding scenery.
- Stock layout conventions used here are grid 90, timing plane 88, blocks 2218–2230. Positions are centimetres, local scale values multiplied by 100, rotations rounded WXYZ × 1000. Block and plane pivots lie on their lower faces. The generated layout.json uses local design coordinates. It does not calibrate the game's spawn location or check your game version. It cannot be imported by renaming it.

Optional arrays in the project (see [Skyloop](../examples/skyloop.json)). All dimensions are metres.

- `flags` use `{"id":"Flag2","base":[4,0,11],"toward":[1,0,0],"size":[0.68,3.6],"color":"orange"}`. Supply the pole foot, horizontal direction of the fabric, width and height. The pole and six strips are physical parts. For an ordered flag pass, add an entry to gates at the required position, e.g. `{"id":"OrangeFlag","kind":"flag","flag":"Flag2","normal":[1,0,0],"side":"right","range_m":[0.4,5.6],"height_m":[0,3.6]}`. Reference a unique flag ID. Looking along the horizontal travel normal, side selects the passing space, not the pole. The right vector is +Y cross normal. The two ranges are near/far from the pole axis and low/high above its base in metres. The resulting timing-only rectangle uses prefab 88 and follows the pole; the fabric direction does not set the timing direction. The same pole can be used again with a different pass ID. See [Skyloop Flags](../examples/skyloop-flags.json).
- `beams` use `{"id":"b1","a":[0,0,3],"b":[2,3,3],"front":[0,0,1],"section":[0.1,0.12],"color":"steel"}`. Endpoints define the long axis. Front must not be parallel to it. Section means width and depth.
- Additional solid colors in ID order 3403–3412 are ochre, brick, plum, leaf, slate, apricot, silver, brown, steel and gold. PolyCube uses local Z for height. The encoder swaps axes and scale together. Preview hues are approximate.

See [local registration](veloci.md) for placement and compatibility checks.

## 4 · Flight screening
[flight.csv](../examples/flight.csv) needs t,x,y,z in increasing seconds and aligned metres. Sample before and after each plane. The checker interpolates sign changes inside the encoded openings. Touching a plane and returning to the same side does not count. A segment crossing the radius-expanded oriented box of any block is flagged. Corners are conservative. Simulator ground, stock launch grid, attitude, propeller shape, controller latency and game rules are outside this test. A camera trajectory can differ from the centre of the aircraft.

report.json shows the expected route, observed time, direction and minimum distance from the path centre to the edge of the timing rectangle. radius_m defaults to 0.15 and max_gap_s to 0.25. Adjust to your evidence. These are screening parameters. A gap still produces a linear preview and triggers review. Never certify the missing segment.

Exit 0 means the command ran successfully. Without --path the report says unverified. Exit 2 means review, with output files available. Exit 1 indicates a data or I/O error. Invalid CLI syntax also uses argparse exit 2, with no report. No directory is reused. HTML is self-contained and embeds the route. Keep real outputs under build/ or private/.

### Synthetic flight

```sh
python simulate.py examples/course.json --laps 3 --speed 5 --out build/simulation
```

The command uses the core requirements. Supply `--points` for corner references as in `course.py build`. The launch, gate centres and signed normals define cubic Bézier segments sampled at 60 Hz. The default is one lap at a nominal 5 m/s. Speed varies along the curves. A preview is limited to 120,000 sampling intervals before the finish and 10,000 repeated gate visits.

Entry gates are visited once. The remaining gates repeat in design order, followed by the lap start for closure. The simulation derives its own expected sequence for the requested lap count. The project and any recording-specific `expected` sequence remain unchanged. To check a multi-lap path with `course.py build` or `veloci.py`, pass the same count as `--laps 3`. It replaces `expected` for that run and still requires every crossing in order.

- `synthetic-flight.csv` contains `t,x,y,z,source`. The optional `source` column marks generated rows as `synthetic`. Rebuilding with this CSV preserves the synthetic label. Existing four-column CSV files still work.
- `layout.json` uses the same encoded geometry as a regular build. `index.html` embeds the trajectory and marks synthetic input.
- `report.json` includes `synthetic: true` for a marked flight. Both commands report `laps` with `start_s`, `end_s` and `time_s` for complete circuits in design order after a passing audit. Partial circuits have no lap time. A review or unverified report has an empty `laps` array.

Use this for visualization and screening only. The generator does not model aircraft dynamics or plan obstacle avoidance. A generated pass cannot establish the actual route, direction, scale or clearance. Review warnings for extra crossings, reversals and contact. As with a recorded path, exit 2 after screening leaves the preview and report available.

## 5 · Timing coverage / 通過判定

Open **正面図** in the offline preview or append `#timing` to its URL (e.g. `#timing-23` for gate 23). All timing rectangles are shown from the approach side. The overview highlights the selection. Green is overlap, amber is a missed opening and red is excess timing area. **次の要確認** cycles through mismatches.

`report.json` → `timing_checks` is independent of route status and requires no flight. For a closed stock frame the reference is the inner rectangle. For a custom plane G, name ordered beams G-0, G-1, … with each b meeting the next a, including closure. Use a simple polygon. Encoded beam centerlines must lie within 2 cm of the timing plane and ends within 2.5 cm of one another. The check averages adjoining endpoints. Open arches, unlinked planes, flags and unsupported contours show `unchecked`, never a pass. `missed_fraction` is relative to the contour area and `outside_fraction` to the timing area. Differences over 1e-8 trigger review, including small rounding effects. No radius, beam thickness or collision inference is applied to these area ratios. Geometry is not modified.

`course.py build --veloci-placement` applies the same BlankCanvas placement as veloci.py before quantization. It writes offline files only and does not access the simulator database. Without this option coordinates stay local.

## 6. Venue review

`course.py build course.json --review rules.json --veloci-placement --path flight.csv --out build/review` checks declared intent against the encoded geometry. These advisory results do not change the route exit status or write to any profile. A missing or ambiguous referenced object is an error. Use unique part IDs.

```json
{
  "passes": {
    "Turn": {"pole":"Post","side":"left","range_m":[0.1,1.85],"height_m":[0.1,1.65]},
    "Over": {"bars":["TopA","TopB"],"ceiling":"Ceiling","inset_m":0.07,"clearance_m":0.04}
  },
  "decor":[{"name":"Lighting","prefixes":["Lamp","Roof"],"margin_m":0.4,"overhead":true}]
}
```

- Keys in passes must match upright timing planes without another checked outline. Pole ID refers to a vertical beam or block in the plane. Side is relative to the declared direction. Measure horizontal distance from its axis and vertical height above its foot, even on a stage. An opposite-side reach beyond the declared near distance triggers wrong_side. Check the travel direction independently against footage.
- For overpasses use level horizontal top members and a flat overhead block spanning the passage. Width uses the outer bar span minus the inset at each end. The required bottom is bar top plus clearance and the top is the ceiling underside. Check protruding lamps separately.
- White indicates required space, purple shows the reference structure, amber indicates missed area. Extra timing area is shown in red for inspection and is not itself a failure on these open passes. shortfall_m is ordered left, right, bottom, top. The route issue checks crossing count and direction when a flight is supplied. Only declared passes are checked this way. Do not infer venue rules from a timing rectangle alone.
- Decor groups match case-sensitive part ID prefixes. overhead hides the group in the initial 3D view only. The per-group report records the nearest part, interpolated time and minimum Euclidean distance along straight trajectory segments to the oriented boxes minus radius_m. Negative values indicate overlap. At a centre inside a part, clearance saturates at minus the radius. Empty groups are missing, absent flight is unchecked. A margin warning is separate from the conservative route collision check. Gaps are interpolated and cannot verify real flight.
- `furnish.py` takes a resolved course and a list of manual anchors. See [example](../examples/indoor-anchors.json). Origin is the floor centre for broadcast, booth and portal, or a ceiling mount for pendant. Local +Z faces forward at yaw_deg 0. Positive 90 degrees faces +X. Optional scale affects dimensions only, count repeats a group along step in local metres. Emissive effects are approximated with stock colours. Generated review.json contains decor groups only. Merge passes from an existing review when needed. Confirm the draft against scans and DVR before use.

### 専用ポールへの変換

[専用ポールの例](../examples/native-poles.json) は passes の pole、side、range_m、height_m を使います。side は進行方向から見た通過側です。試験オプションの対象は pole 規則を持つ全ての面です。必要なものだけを別ファイルにまとめてください。[登録前の確認](veloci.md#ポール専用判定の試験windows--blankcanvas)

## Micro 部品の指定（任意）

[例](../examples/micro-parts.json) のように別 JSON で指定し、[VelociDrone への変換](veloci.md)で使います。指定していない部品は保持します。

- `grid` は `MicroStartGrid`。位置と向きは start、倍率は start.grid_scale（Micro の例は 0.40、省略時は 1）。
- `gates` は [ゲート ID ごとの設定](../examples/micro-native.json) です。`part` は BetaFPVCircle、NewBeeDroneSquare、WhoopDecalGate に対応します。開口中心を center に合わせます。frame の枠、または plane と同じ ID の全 beams・blocks を置換するため、別の装飾にはその ID を使わないでください。
- 各ゲートで `scale`（一様倍率）または `"fit": "opening"` を一つ指定します。fit はコースの opening（幅、高さ、m）をモデル中央の内寸で割り、倍率を0.01刻みに丸めます。ローカル軸の順は奥行き・幅・高さで、奥行きは1です。倍率範囲は0.01〜300。丸は幅と高さを同じにします。
- `timing` は `plane`（省略時、外観を barriers に配置）または `native`（gates 内の元の矩形を置き換える）です。同じ ID にポール専用判定を重ねることはできません。flags と grid は fit・timing の対象外です。
- `flags` は実体の旗 ID ごとに指定します。例は `{"flags":{"F":{"part":"BetaFPVFlag","scale":1.0}}}`。高さ約1.37 m、base に竿を立て、toward に布を向けます。

### 発進と計測の分離

図の点線など、計測前だけ通る経路を最初に確認します。例は [course.json](../examples/course.json) の Entry → A です。通過順に並べたレビュー済み入力で `python course.py draft reviewed-passes.json --entry-count 1 --kind arch --out draft` とすると、先頭1面は初回専用の透明な plane、次の A が計測開始・終了になります。発進台と向きは仮置きです。必要な面が入力にない場合は gates の先頭に追加し entry_count に含めます。旗の指定側だけを覆うように中心・法線・幅・高さを決め、周回用と独立して定義します。発進からの通過検査では、最初の計測開始後の発進専用面、計測前に発進専用面と同時に正方向通過した最終周回面を inactive_crossings に分けます。ゲーム内の判定は別途確認してください。

build の report.launch と Web で初回専用面と計測面を確認します。初回専用面がなく発進方向が計測方向に対して直角・逆向き、または発進点が計測面上か通過後の側なら注意を表示します。これは参考表示で全ショートカットの検出はできません。発進から2周する経路を --laps 2 で検査し、専用面が1回、計測面が3回あることと、専用面を省く経路が不合格になることを確認します。
