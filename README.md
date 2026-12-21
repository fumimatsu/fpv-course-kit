# FPV Course Kit

**現地のゲートを測り、飛行ラインと重ねて、通過方向の間違いを見つける。**
Local tools and a Codex skill for reconstructing FPV race courses. [English quick start](#english-quick-start) · [Field guide](docs/field.md) · [Format](docs/format.md)

## すでに3DGSをお持ちの方 / Start with a trained model

**元動画・Spirula・再学習は不要です。** Python環境を用意したら、標準のバイナリPLYから[向きと実寸を確認](docs/existing.md)できます。Already have a PLY? Skip training and open the local survey page.

```sh
python existing.py private/course.ply --out build/survey
```

`build/survey/index.html` を開きます。AIに任せる場合は以下を使えます。

> private/course.ply は学習済みです。再学習せず、上方向と地面、縮尺を確認し、ゲート候補を出してください。実寸と通過順に根拠がなければ未確定のまま見せてください。ゲームへの登録はまだ不要です。

撮影は360度カメラを推奨します。スマホ単独での復元は検証中です。出来上がったコースは下の「VelociDroneで飛ばす」から確認できます。

このリポジトリを開くと、Codexが手元の資料を調べ、測量やコース作成を進められます。付属の架空コースでは、上を越えて反転し、同じ位置の下段を逆向きに抜けるラインを検査できます。ゲーム、GPU、外部APIキーはデモに不要です。

| 手元の資料 | できること |
|---|---|
| Y-up の3DGS PLY | 高さを絞った俯瞰図を生成し、クリックした地点のX・Zを読む |
| カメラ姿勢と対応点、または測量済み座標 | 三角測量、基準距離での縮尺合わせ、開口4隅からの向き・寸法計算 |
| ゲート・旗・構造物の配置 | 標準部品用の中間JSONと、回転・上面・側面表示付き3Dプレビューを生成 |
| 同じ座標系の飛行軌跡CSV | 通過順、逆走、開口の余裕、接触候補、時刻の欠損を検査 |
| 上下に抜ける四角い開口 | [水平枠も検出する `--horizontal`](docs/gates.md)。上昇・下降は軌跡で判定 |
| 360度撮影のSfMデータとHDZero Nano 90 | [生DVRから確認用の位置を推定](docs/raw-dvr.md)。昼間・左右黒帯付きの4:3映像で検証。欠測あり |
| ゲート候補＋DVRの位置推定結果 | [通過ゲートの自動選別、順序・向きの推定、手元の動画での確認](docs/dvr.md) |
| iPhoneなどの通常動画、2:1全天球動画、同期した魚眼ペア | [Spirulaの導入・撮影・3DGS学習・評価](docs/video.md)を共通CLIで実行。DVRは通過方向の照合にも利用 |
| 同一会場の複数の通常動画 | `--takes` で撮影ごとの画角を推定し、一つの座標系に統合 |
| 上方向と縮尺の分かる点群 | [ゲート候補の検出・順序と方向の確認](docs/gates.md)。別途SciPyを使用 |

> 検出した候補と同じ座標系のDVR軌跡を使って、通過順と進行方向を推定して。複数周で一致した通過と、欠損・逆向き・順序が曖昧な箇所を分けて、映像を確認できる画面にして。

> private/ のスマホ動画は同じコースを別々に歩いたものです。--takes で統合して、各動画の登録率と撮影範囲を確認してください。実測した縮尺とゲートの寸法を使って候補を検出し、DVRで順序と向きを確認できるようにしてください。

## 動画から始める / Start with video

> private/ の動画を確認し、必要ならSpirulaをKit内に導入。短い区間で3DGSを作り、実写と再描画の比較、抜けた区間、縮尺の根拠を報告して。問題があれば原因を調べて再試験し、適した素材で全体の学習まで進めて。公開やゲーム登録はしないで。

Use [the video workflow](docs/video.md) with a local coding agent or manually. Supply one normal phone video or use `--projection equirect` for a stitched panorama. Only the GPU workflow needs Spirula.

**VelociDroneで飛ばす**　[部品の使い方・Skyloopデモ・新規登録と復旧](docs/veloci.md)。通常のビルドではゲームのデータを変更しません。対応するWindows版では、任意の登録ツールが保存DBのバックアップ後にローカルコースを1件追加します。公式のインポート機能ではありません。ゲーム内の接触と計時は試走で確認してください。

## インストール前に試す

[examples/demo.html](examples/demo.html) をダウンロードしてブラウザで開き、右側の Under を押してみてください。1.53秒の下段通過に移動します。Side で上下の違い、Orbit で全体、Play で続きが確認できます。GitHubのファイル表示ではHTMLのソースが開きます。

## 自分のCodexで始める
1. リポジトリを取得し、AGENTS.md のあるフォルダをCodexで開きます。作業用の private フォルダを作り、自分で使用できる素材を置きます。公開用Gitには含めません。
2. 以下をそのまま依頼できます。Skillが候補に出ない場合は [SKILL.md](.agents/skills/reconstruct-fpv-course/SKILL.md) を指定してください。

> $reconstruct-fpv-course まず付属デモを検査して。その後、private にある現地の3DGSとDVRからコースを復元したい。撮影範囲と縮尺の根拠を確認し、最初の2門で試してから全体に進めて。推定箇所と要確認の向きを一覧にし、HTMLで見せて。

3. 開口、向き、進入と周回、装飾の順で確認します。[撮影・検証のコツ](docs/field.md) を参照。素材不足の段階では不明点を残します。

## English quick start

Open this folder in Codex and ask **“Use $reconstruct-fpv-course to run the example and check the direction of the lower gate. Then inventory my local survey in private/.”** The CLI also works independently.

Use Python 3.11 or 3.12. From the repository root create a virtual environment and activate it using the command for your shell.

```sh
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

Run the following once per new output directory. If activation is unavailable on Windows, replace python with .\.venv\Scripts\python.exe after setup.

```sh
python -m pip install -r requirements.txt
python course.py measure examples/survey.json --out build/survey
python course.py build examples/course.json --path examples/flight.csv --out build/demo
python -m unittest discover -s tests -v
```

Open **build/demo/index.html** in a desktop browser. Drag to rotate, use Side to separate the upper and lower gate, then click Under to seek to 1.53 s. Expect **pass** and six crossings. Change the Under normal to [0,0,1] in a copy and rebuild into another folder. Expect **review** with a reverse warning. The demo uses synthetic data only.

To measure a real course, see [input formats and examples](docs/format.md). The HTML includes coordinates and the supplied path. Treat it as private until reviewed. The command-line programs work offline after installation. Using an AI agent may send selected context to its provider. Check your workspace and recording permissions.

## Status & license

Early preview. Prefer 360 capture. Phone-only reconstruction is experimental. Includes a Spirula Studio adapter, [gate review](docs/gates.md), a repository skill and an optional [local VelociDrone installer](docs/veloci.md) for compatible Windows profiles. No simulator binaries. Independent community project. No affiliation with Spirula Studio, VelociDrone or OpenAI. MIT covers the Kit's own code and instructions. Third-party software remains subject to its own terms.

[MIT](LICENSE) applies to this kit and its synthetic fixtures. Third-party applications, user footage and dependencies retain their own terms.
