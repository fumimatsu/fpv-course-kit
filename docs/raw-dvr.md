# 360度地図から生DVRを測位する / Raw DVR review

昼間のHDZero Nano 90で検証した任意機能です。先に短い飛行区間で確認してください。位置を推定できない区間は空きます。俯瞰での確認とゲート候補の絞り込みに使い、通過確定には元映像を照合します。

## 入力を確認

- [Spirula](video.md) で作成した同じ会場の dual-fisheye データ一式。cam0 と cam1 の features、matches.bin、sparse/0 の images.bin と points3D.bin が必要です。元の向きと原点を保った Z 上向きの測量モデルを使います。PLY単体・全天球の展開画像・スマホ地図には未対応です。
- HDZero Nano 90 の 1280×720、中央960×720が有効な映像。左右160pxずつ切ります。90fpsのTSとMP4で検証しました。画角と機体のカメラ取付角を確認し、通常の16:9録画には使わないでください。
- OSDマスクは、中央の960×720に合わせたグレースケールPNGです。画面固定の文字・ロゴを黒、照合に使う部分を白にします。表示がない場合は全白にできます。映像やマスクは手元で管理してください。
- --meters-per-unit と --ground は [ゲート検出](gates.md) の --frame spirula と同じ値を使います。--uptilt は機体に対するカメラ上向き角度（度）。--start と --end はこの動画の秒数です。切り出し済みの動画では元録画からのオフセットを二重に足さないでください。

## Run locally

Use a fresh output folder on a drive with room for images and feature copies. The example numbers are placeholders. Replace them with measurements. Start with a short, moving segment with visible landmarks.

```sh
python -m pip install -r requirements-dvr.txt
python raw_dvr.py build/dual/data private/race.ts --mask private/visible.png --start 4 --end 14 --uptilt 51 --meters-per-unit 1 --ground 0 --frame-step 60 --out build/dvr-test
```

--frame-step selects numeric survey image stems divisible by that value. For example, 60 selects 00060, 00120, etc. Check actual names and frame spacing before choosing it. The default 1 uses all registered views and may require substantial GPU memory. Do not assume the survey frame numbering matches seconds. --workers 1 to 4 controls CPU motion estimation.

The program indexes original SIFT observations against reciprocal point tracks, samples DVR timestamps at 30 Hz, matches in Spirula and combines fisheye PnP with relative motion and a flight dynamics prior. No venue gate geometry is supplied. Estimation stays in the metric survey frame. CSV coordinates are Kit metres (-X, Z minus ground, Y). Do not apply this transform twice.

## 読み方

- quality.json の samples は抽出数、pnp は位置を直接推定できた数、anchors は動きとの整合を確認した基準点数です。retained は前後からの推定を含む出力行数です。
- flight.csv の時刻は動画の先頭基準です。0.5秒を超える基準点の空白と前後0.35秒、および両端の不安定な区間は省き、omitted_s に記録します。残りが半分未満などの場合は出力を中止します。短い区間にも誤測位は残り得ます。
- [infer.py](dvr.md) に渡す前に、同じ座標系の候補と複数地点で照合してください。急降下、上下通過、似た形の連続ゲートでは特に注意し、欠測を補間して裏付けに使わないでください。別周回で補えるか確認します。自動確定や操作用の経路には使いません。
