# 室内スキャン / Indoor scan

[既存モデルの確認](existing.md)で向きと縮尺を確認し、床をほぼ0 mに合わせる。家具と壁の方向が座標軸に平行になるよう --yaw を指定する。--bounds は回転後の x最小 z最小 x最大 z最大。例は仮の範囲。

```sh
python indoor_scan.py hall.ply --calibration calibration.json --yaw 0 --bounds -5 -8 17 12 --out build/scan
```

- index.html と同階層のPNGを一緒に開く。室内・天井・床を切り替え、種類を選択して保存すると候補IDのJSONをダウンロードする。scan.json は検出値、blocks.json は全候補の部品。PNGは点の投影であり、Gaussianのレンダリングではない。
- 同じ入力とオプションで --course bare.json --ids candidate-ids.json を追加し、別の --out に実行すると選択した部品を加えた course.json と追加部品用 review.json を作る。IDは入力や範囲が変わると再利用不可。--ids を省くと全案を重ねるので重複や矛盾があり得る。既存の装飾がない同一座標の解決済みコースを使う。
- --reference は別に作った比較用の軸平行な長方形の配列。各要素に center と span を XYZ の m で指定。赤い破線は表示専用で検出には使わない。
- --mirror-z は標準の座標変換後にZを反転する必要がある資料専用。回転はその後で x'=cos(a)x−sin(a)z, z'=sin(a)x+cos(a)z。二重に変換しない。
- 25 cm区画の支持数で床付近±30 cmと床上2〜9 mから各1面を推定。上下の平面を自動で全面に張ることはしない。垂直面は高さ方向の支持が連続する軸平行の帯で、ガラス、間仕切り、棚が混ざる。斜面・曲面・複数階には不向き。
- 色付き点群の明部、暖色、小型のピンク系塊を照明・座席候補とし、水平面を天板候補とする。4枚以上の繰り返し縦面の間は客席の補間案。脚や吊り線の形状は推測で、現場の認識・物体数の確定ではない。
- Review before installation. Run course.py build with --path, --laps, --review and --veloci-placement on both drafts and compare event order and clearance. A synthetic path is not evidence of a real flight.

### 天井の青い枠と白色灯

天井タブの「青い天井枠」は色付き点群専用。天井±29 cm で B > 0.58、B−R > 0.19、B−G > 0.10 の連結成分を取り、±9 cm に残った点の XZ 10〜90 百分位で軸平行の枠を推定する。各辺10区画中7以上に各2点以上、中央70%四方に青い点の12%以下を要求する。scan.json の edge_bins と interior_fraction で確認できる。位置合わせの回転がずれると検出しにくい。

標準ブロックで青枠4辺、内縁4辺、背板を組む。縁幅や厚みは表現用。天井の穴や発光は生成しない。白色灯は明点の中央帯が左右または前後の薄い側の52%未満なら分割し、gap に隙間を挟む軸を記録する。既存の梁との重なりは別途確認する。

### 選択範囲から門・画面・客席を組む

`python venue_features.py hall.ply calibration.json regions.json build/structures --bounds -5 -8 17 12 --yaw 0`

regions.json は例として `{"portal":[[-14,0.12,1],[-2,2.6,6]],"screen":[[-2.2,0.06,-3],[-1.8,2.96,3]],"booth":[[1,0.2,-7],[13,2.4,-5]]}`。各キーは任意で、室内の軸合わせ後の XYZ 最小・最大を指定。--bounds は床・天井と反復仕切りを探す室内の XZ 範囲。門は室外にはみ出してもよい。必要なら --mirror-z も合わせる。

- portal は X 方向に並ぶ明るい門の左右柱と上辺を測り、間を黒い側板と屋根でつなぐ。柱の下部・上辺の支持、3本以上の反復と間隔を確認する。入口・終端の接続は別に確認。
- screen は +X 側から見る YZ 面。左右と上下の密度ピークと中央の疎な分布を利用。無地の画面と枠に近似する。窓等の誤認に注意。
- booth は X 方向の反復仕切り、赤系の座面と暖色帯を使う。通路は +Z 側。テーブルや向かい合わせの座席の造形は仮定。吊り灯は室内で検出した候補のみ。
- features.json は推定値、blocks.json は標準部品。手動で範囲と種類を指定する半自動処理。床をほぼ Y=0 に合わせた標準的な室内向け。既設装飾の二重配置を避け、置換後は course.py build で経路と余裕を再検査する。
