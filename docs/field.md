# 現地から設計へ ｜ Field workflow

## 1. 撮影と仕分け
設営後に外周を一周し、各門の正面・斜め・裏を歩く。根元、上端と隣の障害物が一緒に写る位置で視差を稼ぐ。発進台からの景色も残す。実測した内幅・高さ・地面上の離れた2点の水平距離と、別の検算距離を記録する。飛行映像は発進前から1周後の再通過までが理想。コース図はセクションの候補。連続する3地点と背景を映像で照合する。

FFmpegがあれば素材をローカルで下見する例。既存画像を上書きしない。出力先 private/run1 を先に作る。

```sh
ffmpeg -n -ss 5 -i private/flight.mp4 -t 10 -vf "fps=2,scale=960:-2" private/run1/flight-%03d.jpg
```

360度の両眼は対応する時刻とレンズを保持する。撮影者、棒、レンズ外縁をマスクし、小区間でSfMを試す。未接続区間、二重の支柱、周回後のずれを直してから学習する。OSD付きDVRは照合用に残す。生魚眼を平面画像として扱わない。外部SfMや3DGS学習器はリポジトリに同梱していないが、動画から3DGSを作る場合は [動画ガイド](video.md) の `pipeline.py install` でローカルに Spirula を導入できる。点群とカメラ姿勢を同じ座標で書き出す。

## 2. 根拠を追える測量
- 俯瞰で白線・円弧・基準点を探す。地面と支柱高さで別々に切る。原点、上、前、距離、変換済みかを記録。実測不明なら暫定縮尺とし、異なる会場の倍率を流用しない。
- 動く布は一時刻の形を参考にし、固定支柱と縫い目を複数視点で測る。支柱間と開口の内寸は異なる。奥ほど外れるなら縮尺と回転、全体が平行にずれるなら原点、一部だけなら局所的なSfMのずれや設営変更を確認。
- 表を private/run1/notes.md に残す。列の例は ID、映像名、秒数、観測した角、使わなかった検算フレーム、推定誤差、要試走項目。残差が小さくても同じ場所を誤認すれば結果は誤る。

## 3. 特殊区間と試験
橋下から折り返す場合は上・横・FPVで、下段だけの法線も確認する。上下段を一つの広い面にまとめない。旗は実体の柱と飛ぶ側の計測面を分ける。進入時だけ使う面、周回開始面、物理的に横切るだけの面を区別する。地面、スタート台、旋回中の機体姿勢はこの検査の対象外。

DVRの位置推定が切れた場合は、前後を長い直線で接続して通過確認に使わない。区間を分け、未確認の門を記す。機体中心とカメラ位置の差にも注意。コース完成後は別の周回を検算に使い、発進・リセット、進入、連続周回、逆方向、接触を本人の環境で試す。

## English field notes
Capture the built course from both sides of every opening. Measure two independent distances and keep a separate flight for validation. Check loop closure before training. Use fixed posts for geometry and a single instant for moving fabric. Do not infer a gate's direction from the drawing alone. For a bridge or split-S, compare side and overhead views against cockpit frames just before and after the crossing. Keep missing intervals explicitly unverified. Save evidence and decisions next to each private project.
