# FPV Course Kit

**現地のゲートを測り、飛行ラインと重ねて、通過方向の間違いを見つける。**
Local tools and a Codex skill for reconstructing FPV race courses. [English quick start](#english-quick-start) · [Field guide](docs/field.md) · [Format](docs/format.md)

このリポジトリを開くと、Codexが手元の資料を調べ、測量やコース作成を進められます。付属の架空コースでは、上を越えて反転し、同じ位置の下段を逆向きに抜けるラインを検査できます。ゲーム、GPU、外部APIキーはデモに不要です。

| 手元の資料 | できること |
|---|---|
| Y-up の3DGS PLY | 高さを絞った俯瞰図を生成し、クリックした地点のX・Zを読む |
| カメラ姿勢と対応点、または測量済み座標 | 三角測量、基準距離での縮尺合わせ、開口4隅からの向き・寸法計算 |
| ゲート・旗・構造物の配置 | 標準部品用の中間JSONと、回転・上面・側面表示付き3Dプレビューを生成 |
| 同じ座標系の飛行軌跡CSV | 通過順、逆走、開口の余裕、接触候補、時刻の欠損を検査 |
| 生の360度映像・DVRだけ | Codexと素材の選別・対応点確認から開始。姿勢推定・3DGS学習には別のソフトが必要 |

**試作版の境界**　出力はローカルで検査する設計データです。VelociDroneに直接インポートできる .trk の生成、VDGSプラグインの導入、ゲームのDBへの登録、自動公開は行いません。ゲーム内の接触・計時は別途試走してください。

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

Early preview. Includes an offline geometric review, a small experimental VelociDrone stock-part layout writer and a repository skill. No raw-video-to-3DGS trainer, automatic gate detector, playable track importer or simulator binaries. Independent community project. No affiliation with VelociDrone or OpenAI.

[MIT](LICENSE) applies to this kit and its synthetic fixtures. Third-party applications, user footage and dependencies retain their own terms.
