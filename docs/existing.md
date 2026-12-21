# 学習済み3DGSから始める / Start with an existing model

元動画、カメラ姿勢、Spirula、GPUは不要です。標準の非圧縮 binary little-endian PLY が対象です。先頭要素が vertex、プロパティは float / double / uchar で XYZ が必要です。色なしの点群も使えます。SPZ、SOG、SPLAT、圧縮PLYは元の編集ツールで標準PLYとして別名保存してください。拡張子だけを変更しても読めません。

## 1　座標を調べる

```sh
python -m pip install -r requirements.txt
python existing.py private/course.ply --out build/survey
```

build/survey/index.html をブラウザで開きます。PNGも同じフォルダーに置いてください。model.json は頂点数、サンプリング間隔、投影範囲などの記録です。密度図は最大200万点、各軸の中央99%を目安に描くため、端や細い部品が見切れることがあります。検出には元のPLYを使います。

1. +Y、−Y、+Z を切り替え、側面で地面が下に来るか、俯瞰で既知の目印が左右反転していないか確認します。−Y は Spirula の一部の書き出しに対応します。傾いた場合は水平に整列したコピーを使います。
2. 俯瞰で同じ高さの2点をクリックし、実測距離をメートルで入力します。離れた基準点が適しています。3回目のクリックでやり直せます。既知の倍率を直接指定する場合はメートル単位なら 1 です。別の長さと照合し、根拠がないときは図の確認で止めてください。
3. 側面で地面をクリックするか、向きを直した後の地面の高さを元の単位で入力します。表示される --ground は変換後のメートル値です。図のクリックは概算なので、実測値を優先します。`Copy / コピー` で CLI options を控え、あわせて `Save calibration.json` で設定ファイルを保存しておくと次の手順が確実です。

## 2　俯瞰図と候補を作る

以下は架空の例です。保存した `calibration.json` を `--calibration` で渡すか、CLI options（`--frame` 〜 `--ground`）を両コマンドに同じ値で指定します。`--bounds` は変換後の X、Y、Z の最小・最大。`--span` と `--height` は支柱・横棒の中心間隔です。

```sh
python plan.py private/course.ply --calibration private/calibration.json --bounds -50 50 0.3 4 -40 40 --out build/posts
python -m pip install -r requirements-gates.txt
python detect.py private/course.ply --calibration private/calibration.json --span 2.8 --height 2.8 --out build/gates
```

[候補画面](gates.md)で枠を選択し、実際の開口寸法を確認します。レース順と向きはコース資料、本人の記憶、DVRなどで照合します。PLY単体では生DVRの自動測位に必要な参照画像とSfM対応点は復元できません。位置合わせ済みの軌跡があれば [DVR照合](dvr.md) を利用できます。最後に [VelociDroneの部品化](veloci.md) へ進みます。

## English

Use an uncompressed vertex-first binary little-endian XYZ PLY. No source footage or trainer is required. Open the first command's survey page, choose the up axis, click two points at equal height and enter their measured separation in metres or a known metres-per-unit ratio. Click the floor in the side view. Verify orientation and a second independent distance. Copy the same options to both commands, replacing the example bounds and frame dimensions. The views show sampled centre density. Keep uncertain timing order and direction open until confirmed by race evidence.
