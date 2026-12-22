# ゲート候補を調べる / Find gate frames

通常のデモや動画処理にはSciPyは不要です。検出を使う場合だけ、仮想環境で以下を実行します。

```sh
python -m pip install -r requirements-gates.txt
python detect.py build/takes/model/model.ply --frame spirula --meters-per-unit 1 --span 2.8 --height 2.8 --out build/gates
# existing.py で保存した calibration.json を使う場合
python detect.py private/course.ply --calibration private/calibration.json --span 2.8 --height 2.8 --out build/gates
```

**コマンド中の数値は例です。** 縮尺が不明な場合は、点群上の既知の2点間の距離で実測距離を割り、1単位あたりのメートル数を求めてください。別の実測距離で照合します。支柱の中心間隔を --span、上下の枠の中心間隔を --height に指定します。内寸は別に測ります。値はすべてメートルです。

- --frame spirula は検証したSpirulaの --export-y-up 1 で、上空が格納座標の負Yとなる場合に使用します。変換は (x, -y, -z)。一般の正Y上向きPLYは --frame y-up でそのまま使用します。傾いた点群は事前に整列してください。--ground は軸変換・倍率適用後の地面のY座標で、出力時に差し引きます。上向きと地面を画像で確かめます。
- candidates.png は候補図、candidates.json は座標、index.html はローカル確認画面です。地図上の同じ場所を繰り返しクリックして上下段を切り替えられます。正面断面は候補面から前後35cmの範囲です。
- 矢印の初期方向は任意です。DVRで向きを確認し、必要なら Reverse で反転。Clear W/H に実際の開口内寸を入力し、通過順に Add pass を押します。同じ開口も繰り返し指定できます。Export gate list で選んだ通過面のJSONを保存します。作業中の選択は再読込で失われます。
- 保存ファイル `reviewed-gates.json` から、以下のコマンドで [course.json](format.md) の雛形と確認メモを作れます。雛形の `start`（仮配置）や `entry_count`・枠形状を補ってから `course.py build` で検証してください。

```sh
python course.py draft private/reviewed-gates.json --out build/draft
```

- 出力は plane（計時面）です。枠や衝突形状は寸法を別途確認してから追加してください。sources は各計時面の候補IDです。選択した座標は推定値なので、ゲートごとの中心や高さを確認してから利用します。

## 候補が0件のとき / No candidates

`no_candidates` は検索が完了し、条件に合う候補が0件だったことを示します（終了コード0）。`index.html` の地図上部、標準出力のJSON、`candidates.json` の `diagnostics` に確認のヒントが出ます。再実行するときは新しい `--out` を指定してください。

| `reason` | 確認すること |
|---|---|
| `insufficient_posts` | 支柱候補が2本未満。縮尺、上方向、地面、高さ指定、点群の密度と撮影範囲を確認します。 |
| `span_mismatch` | 幅の合う組がありません。`--span` に支柱の中心間隔を指定したか、縮尺と実測値が一致するか確認します。 |
| `frame_geometry` | 幅の合う組はあります。`--height` と縮尺を確認し、横棒や支柱の欠損、開口部の遮蔽を探します。 |
| `below_min_score` | 枠の形状は見つかりました。`best_score` を目安に `--min-score` を下げ、弱い候補を目視確認します。 |

どの場合も縮尺（`--meters-per-unit`）、`--span`、`--height`、上方向（`--frame`）を確認してください。たとえば支柱間隔が2.8 mの合成PLYで縮尺を2.5倍にすると、`--span 2.8` に合う組が0になり、`median_nearest_post_m` は約7 mになります。最近傍の支柱が別の門や壁に属することがあります。表示値は現在の縮尺で計算した参考値です。自動補正は行いません。

A completed search with no matches exits 0. The CLI and `candidates.json` share a `diagnostics` object with `reason`, `post_count`, `matching_pairs`, `median_nearest_post_m`, `best_score` and bilingual hints. The HTML shows the counts and hints above the map. Nearest-neighbour distances use the supplied scale. The median is null with fewer than two posts, and the score is null if no frame reached scoring. Check independent measurements before changing scale or span. If filtering leaves no usable points, the command still exits 1.

## 上昇・下降するタワー / Vertical traversal

上のコマンドに `--horizontal` を追加すると、直立枠の上辺につながる水平な正方形も探します。水平開口の一辺は `--span` です。地図の黄色い四角と H 番号が候補です。UP は上昇、DOWN は下降。断面図の上下は地面に平行な局所軸 `up` です。書き出した計時面ではこの軸も保持してください。

候補を [DVRの通過推定](dvr.md) に渡して順序を確認します。複数段を一気に下る場合や同じ開口を往復する場合があります。タイムスタンプと映像を見比べてください。タワーに入る際は空しか映らず測位が途切れやすく、斜めのかすめ飛行や隣の穴への誤測位にも注意が必要です。欠落をまたぐ交差は自動採択されません。

With `--horizontal`, the detector tests both sides of each upright crossbar for a square with four supported rails and a clear centre. When Gaussian scales are available, this extra pass discards splats with a largest sigma of 8 cm or more to suppress broad sky artefacts. This can also hide real material. Inspect the unfiltered slice and footage before accepting any opening. Standalone hoops, tilted shafts and rectangles are outside this search.

Horizontal candidates use +Y as their unsigned axis, `up` in the XZ plane and `height_m` equal to the span. Inference computes both offsets in the plane basis. If one direction has no clean observations but gap-only crossings on at least as many laps as the other direction (minimum two and at least the configured lap threshold), `opposite_gap_conflict` holds the apparently clean direction for manual review. Check the individual events in evidence.csv. A gap never votes for a pass.

## Detection assumptions

The detector reads the Kit's binary PLY format. Supply a verified metres-per-unit factor and approximate rail centre spacing. No prior gate positions are needed. A ground-aligned scene is required. Use the same coordinate conversion for the start, camera path and subsequent measurements.

It bins visible Gaussian centres into 10 cm cells and finds dense vertical supports, pairs posts within --tolerance (default ±0.45 m) of the requested span, then scores both sides, the crossbar and the clear centre. Centre height is inferred from the top rail and supplied height. The support score (0–24 before penalties, minimum 21 by default) is a heuristic. Use --min-score 0 to inspect weaker geometrically plausible candidates, or raise the threshold for a shorter list. No candidates can mean insufficient coverage, a bad scale or an unusual shape.

Try each distinct gate size separately. Flags, overhead planes, tilted frames, wide arches and hexagonal openings need specific review. Towers can have several real faces but only one race route. A truss, fence or unused face can produce a convincing proposal. The sign of normal_axis, the timing order and the safe clear opening cannot be inferred from the proposed frame alone. Review the DVR and the signed crossing report before accepting. Generated HTML contains derived location data. Keep it private until cleared.
