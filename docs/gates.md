# ゲート候補を調べる / Find upright frames

通常のデモや動画処理にはSciPyは不要です。検出を使う場合だけ、仮想環境で以下を実行します。

```sh
python -m pip install -r requirements-gates.txt
python detect.py build/takes/model/model.ply --frame spirula --meters-per-unit 1 --span 2.8 --height 2.8 --out build/gates
```

**コマンド中の数値は例です。** 縮尺が不明な場合は、点群上の既知の2点間の距離で実測距離を割り、1単位あたりのメートル数を求めてください。別の実測距離で照合します。支柱の中心間隔を --span、上下の枠の中心間隔を --height に指定します。内寸は別に測ります。値はすべてメートルです。

- --frame spirula は検証したSpirulaの --export-y-up 1 で、上空が格納座標の負Yとなる場合に使用します。変換は (x, -y, -z)。一般の正Y上向きPLYは --frame y-up でそのまま使用します。傾いた点群は事前に整列してください。--ground は軸変換・倍率適用後の地面のY座標で、出力時に差し引きます。上向きと地面を画像で確かめます。
- candidates.png は候補図、candidates.json は座標、index.html はローカル確認画面です。地図上の同じ場所を繰り返しクリックして上下段を切り替えられます。正面断面は候補面から前後35cmの範囲です。
- 矢印の初期方向は任意です。DVRで向きを確認し、必要なら Reverse で反転。Clear W/H に実際の開口内寸を入力し、通過順に Add pass を押します。同じ開口も繰り返し指定できます。Export gate list で選んだ通過面のJSONを保存します。作業中の選択は再読込で失われます。
- 保存ファイルの gates を [course.json](format.md) に移し、同じ座標系のスタート位置・向き、ラップ設定を補います。出力は plane（計時面）です。枠や衝突形状は寸法を別途確認してから追加してください。sources は各計時面の候補IDです。選択した座標は推定値なので、ゲートごとの中心や高さを確認してから利用します。

## Detection assumptions

The detector reads the Kit's binary PLY format. Supply a verified metres-per-unit factor and approximate rail centre spacing. No prior gate positions are needed. A ground-aligned scene is required. Use the same coordinate conversion for the start, camera path and subsequent measurements.

It bins visible Gaussian centres into 10 cm cells and finds dense vertical supports, pairs posts within --tolerance (default ±0.45 m) of the requested span, then scores both sides, the crossbar and the clear centre. Centre height is inferred from the top rail and supplied height. The support score (0–24 before penalties, minimum 21 by default) is a heuristic. Use --min-score 0 to inspect weaker geometrically plausible candidates, or raise the threshold for a shorter list. No candidates can mean insufficient coverage, a bad scale or an unusual shape.

Try each distinct gate size separately. Flags, overhead planes, tilted frames, wide arches and hexagonal openings need specific review. Towers can have several real faces but only one race route. A truss, fence or unused face can produce a convincing proposal. The sign of normal_axis, the timing order and the safe clear opening cannot be inferred from the proposed frame alone. Review the DVR and the signed crossing report before accepting. Generated HTML contains derived location data. Keep it private until cleared.
