# FPV Course Kit · Public Preview

[Download / ダウンロード](https://github.com/fumimatsu/fpv-course-kit/releases) · [Codex Skill](.agents/skills/reconstruct-fpv-course/SKILL.md)

リリース一覧で最新の Public Preview を選び、Assets の `fpv-course-kit-v…zip` を展開してください。手順はZIP内の README に合わせてください。

360度映像または学習済みPLYからの復元を推奨します。スマホ単独は検証中です。実寸と通過順を確認してからシミュレーターで試走してください。

**現地のゲートを測り、飛行ラインと重ねて、通過方向の間違いを見つける。**  
Local tools and a Codex skill for reconstructing FPV race courses.  
[English quick start](#english-quick-start) · [Field guide](docs/field.md) · [Format](docs/format.md)

---

## 1. まずは30秒で試す（インストール不要）

[examples/demo.html](examples/demo.html) をダウンロードしてデスクトップブラウザで開いてみてください（GitHub上ではHTMLソースが表示されるため、ダウンロードしてローカルで開きます）。

- 右側一覧の **Under** をクリック → `1.53 s` の下段通過に移動
- 上部の **Side** で上下段の違い、**Orbit** で全体、下部の **Play** で連続再生を確認

ゲーム本体・GPU・外部APIキーはデモに不要です。付属の架空コースでは、上を越えて反転し、同じ位置の下段を逆向きに抜けるラインを検査できます。

---

## 2. 手元の素材からルートを選ぶ

| 手元にあるもの | 最初にやること | ガイド |
|---|---|---|
| **学習済み 3DGS / 点群（`.ply`）** | 元動画・Spirula・再学習は不要。向き・実寸・地面を確認し、ゲート候補を出す | [学習済みモデルから始める](docs/existing.md) |
| **スマホ動画・360度動画** | Spirula を Kit 内に導入し、短区間で品質確認してから 3DGS を学習する（360度カメラ推奨、スマホ単独は検証中） | [動画から3DGSを作る](docs/video.md) |
| **飛行軌跡CSV・DVR映像** | 通過ゲート・順序・進行方向を推定し、手元のMP4映像と見比べて確定する | [DVR照合](docs/dvr.md) / [HDZero生DVR測位](docs/raw-dvr.md) |
| **設計済みコース（`course.json`）** | 3Dプレビューで接触・逆走を検査し、任意で Windows 版 VelociDrone に新規1件登録する | [VelociDroneで飛ばす](docs/veloci.md) |

---

## 3. セットアップと初回デモ（日本語）

Python **3.11 または 3.12** を使用します（リポジトリ直下で実行）。macOS / Linux で Python 3.11 を使う場合は `python3.12` を `python3.11` に置き換えてください。仮想環境の有効化後は `python` が使えます。

```sh
# macOS / Linux (Python 3.12)
python3.12 -m venv .venv
source .venv/bin/activate
```

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> Windows でスクリプト実行ポリシーにより有効化できない場合は、以降の `python` を `.\.venv\Scripts\python.exe` に置き換えて実行できます。

依存パッケージをインストールします（迷ったら全機能入りの `requirements-all.txt` が簡単です）。

```sh
# 最小構成（測量・コース生成・3Dプレビュー・動画パイプライン）
python -m pip install -r requirements.txt
# ゲート自動検出まで使う場合（+ SciPy）
python -m pip install -r requirements-gates.txt
# 全機能まとめて導入（+ OpenCV / 生DVR測位）
python -m pip install -r requirements-all.txt
```

環境チェックと付属デモの実行（出力先 `--out` には毎回新しいフォルダ名を指定します）：

```sh
python pipeline.py doctor
python course.py measure examples/survey.json --out build/survey
python course.py build examples/course.json --path examples/flight.csv --out build/demo
python -m unittest discover -s tests -v
```

ブラウザで `build/demo/index.html` を開きます。Mac では `open -a Safari build/demo/index.html` で開けます。Apple Silicon Mac で Python 3.11・3.12 のテストを実行し、Safari で付属デモの視点変更、Under への移動、再生を確認しました。VelociDrone への登録は Windows 専用です。

### 飛行記録なしでコースを試す

```sh
python simulate.py examples/course.json --laps 3 --out build/simulation
```

`build/simulation/index.html` を開いて **Play** を押します。最初の Entry は進入専用です。A から A までが1周で、通過済みの行に ✓ が付きます。実際の飛行記録がある場合は上の `course.py build --path` を使ってください。

模擬軌跡はゲートの中心と指定方向から生成します。障害物を自動で避ける機能はありません。`review` の場合もプレビューを開いて警告を確認できます。`pass` は生成した軌跡に対する判定です。現地の順序・向き・安全性は別途確認してください。[出力仕様](docs/format.md#synthetic-flight)

### Unity 6 版 VelociDrone で Skyloop を飛ばす（Windows）

Windows の Unity 6 版（6000.3.26f1）で、[通常版・5面](examples/skyloop.json)と[旗付き版・8面](examples/skyloop-flags.json)を別コースとして登録し、両方でパイロットが飛行を確認しました。3DGS は測量に使い、ゲーム内には標準部品で組んだコースを配置します。ローカル登録は非公式です。

**まずはプレビュー。** セットアップ後に次を実行し、`build/skyloop-flags/index.html` を開きます。付属の模擬軌跡では、最初のスタート通過を含めて2周で17回通過します。

```powershell
python course.py build examples/skyloop-flags.json --path examples/skyloop.csv --out build/skyloop-flags
```

**ゲームに追加する場合**は、プロファイル作成後に VelociDrone を完全終了します。次の手順は新規登録用です。登録済みなら `verify` だけで照合できます。

```powershell
python veloci.py catalog
python veloci.py check examples/skyloop-flags.json --path examples/skyloop.csv --name FPVKit_Skyloop_Flags
```

確認に成功したら、以下の `install` がユーザーDBを未使用の出力先にバックアップしてから、新しいコースを1件追加します。既存コースは上書きしません。付属CSVは模擬軌跡のため、登録時に `--allow-unverified` を指定します。

```powershell
python veloci.py install examples/skyloop-flags.json --path examples/skyloop.csv --name FPVKit_Skyloop_Flags --confirm FPVKit_Skyloop_Flags --allow-unverified --out private/skyloop-flags-backup
python veloci.py verify examples/skyloop-flags.json --path examples/skyloop.csv --name FPVKit_Skyloop_Flags
```

ゲームを起動し、**Single Player → Change Track → FPVKit_Skyloop_Flags → FLY**。Unity 6 版で保存後に回転の四元数の全成分が符号反転しても、`verify` は同じ姿勢として照合します。[登録・照合・復旧の詳細](docs/veloci.md)

#### フラッグの通過順と範囲を設定する

`flags` に支柱と布を置き、**通過させたい順番で** `gates` に `kind: "flag"` を挿入します。たとえば下段ゲートの直後に置く4番目の判定は次の設定です。

```json
{"id": "OrangeFlag", "kind": "flag", "flag": "Flag2", "normal": [1, 0, 0], "side": "right", "range_m": [0.4, 5.6], "height_m": [0, 3.6]}
```

- `flag` は `flags` 内の支柱ID、`id` は通過判定の固有名です。支柱を動かすと判定面も追従します。
- `normal` は水平な通過方向です。その方向を向いて、竿の右を飛ぶなら `right`、左なら `left` を指定します。右を飛ぶと竿は機体の左に見えます。
- `range_m` は竿の軸からの横距離、`height_m` は根元からの高さです。どちらもメートル単位で下限、上限の順に指定します。

| 順番 | 通過する場所 | 竿からの横距離 | 高さ |
|---|---|---|---|
| 1〜3 | 水色スタート → オレンジ上段 → 折り返して水色下段 | — | — |
| 4 | オレンジ旗の右 | 0.4〜5.6 m | 0〜3.6 m |
| 5 | 紫旗の左 | 0.4〜4.4 m | 0〜3.6 m |
| 6〜7 | 紫ゲート → ピンクゲート | — | — |
| 8 | 水色旗の左 → スタートへ | 0.4〜5.6 m | 0〜3.6 m |

アップデート後は、同じ配置の5面版と8面版で周回計時を比較できます。8面版では旗の逆側・範囲外・逆走・飛ばしで順番が進まないかも確認してください。これらの逸脱例のゲーム内判定は未確認です。

### 学習済みPLYを調べる

学習済みPLYから始める場合は、セットアップ後に以下を実行して `build/model-survey/index.html` を開きます：

```sh
python existing.py private/course.ply --out build/model-survey
```

保存した `calibration.json` はそのまま `plan.py --calibration` や `detect.py --calibration` に渡せ、ゲート確認画面やDVR確認画面の保存JSONから `python course.py draft <reviewed.json> --out build/draft` で `course.json` の雛形を作れます。VelociDrone に登録する場合は `--kind arch` を付けると、開口の周りに見える仮の枠も入ります（既定は計時面のみ）。

---

## 4. AIエージェントに任せる（Codex / Claude Code / Gemini CLI）

1. リポジトリを取得し、`AGENTS.md` のあるフォルダを Codex 等で開きます。
2. 作業用の `private/` フォルダを作り、自分で使用権のある素材を置きます（`.gitignore` 対象のため公開Gitには含まれません）。
3. 目的に応じて、以下の依頼文をそのまま使えます（Claude Code では `$reconstruct-fpv-course` の代わりに `/reconstruct-fpv-course` と入力します。Skillが候補に出ない場合は [SKILL.md](.agents/skills/reconstruct-fpv-course/SKILL.md) を指定してください）。

**まずはデモと手元資料の確認から：**

> $reconstruct-fpv-course まず付属デモを検査して。その後、private にある現地の3DGSとDVRからコースを復元したい。撮影範囲と縮尺の根拠を確認し、最初の2門で試してから全体に進めて。推定箇所と要確認の向きを一覧にし、HTMLで見せて。

**学習済み 3DGS（`.ply`）から始める：**

> private/course.ply は学習済みです。再学習せず、上方向と地面、縮尺を確認し、ゲート候補を出してください。実寸と通過順に根拠がなければ未確定のまま見せてください。ゲームへの登録はまだ不要です。

**動画から 3DGS を作る：**

> private/ の動画を確認し、必要ならSpirulaをKit内に導入。短い区間で3DGSを作り、実写と再描画の比較、抜けた区間、縮尺の根拠を報告して。問題があれば原因を調べて再試験し、適した素材で全体の学習まで進めて。公開やゲーム登録はしないで。

**複数のスマホ動画（別テイク）を統合して候補を出す：**

> private/ のスマホ動画は同じコースを別々に歩いたものです。--takes で統合して、各動画の登録率と撮影範囲を確認してください。実測した縮尺とゲートの寸法を使って候補を検出し、DVRで順序と向きを確認できるようにしてください。

**DVR軌跡から通過順・方向を推定して確認画面を作る：**

> 検出した候補と同じ座標系のDVR軌跡を使って、通過順と進行方向を推定して。複数周で一致した通過と、欠損・逆向き・順序が曖昧な箇所を分けて、映像を確認できる画面にして。

開口 → 向き → 進入と周回 → 装飾の順で確認します。[撮影・検証のコツ](docs/field.md) も参照してください。

---

## 5. 主なコマンド早見表

| コマンド | 役割 | 追加依存 |
|---|---|---|
| `python existing.py <model.ply> --out <dir>` | 学習済みPLYの上方向・縮尺・地面を対話確認し、`calibration.json` を書き出す | なし |
| `python plan.py <model.ply> --calibration ... --bounds ... --out <dir>` | 高さを絞った俯瞰図を作り、クリックで X, Z 座標を読む | なし |
| `python pipeline.py doctor / install / inspect / run / assess` | 環境診断、Spirula導入、動画（単体・360度・複数テイク）の3DGS学習・評価 | なし（GPU学習時のみSpirula） |
| `python detect.py <model.ply> --calibration ... --span ... --height ... --out <dir>` | 直立・水平（`--horizontal`）のゲート候補検出と確認HTML生成 | `requirements-gates.txt` |
| `python simulate.py <course.json> --laps 3 --out <dir>` | 模擬飛行のCSVと周回タイム付きプレビューを生成 | なし |
| `python raw_dvr.py <survey> <video> ... --out <dir>` | 360度SfM地図と HDZero Nano 90 生DVRから確認用軌跡CSVを生成（昼間4:3検証済・欠測あり） | `requirements-dvr.txt` |
| `python dvr_path.py <images.bin> ... --out <flight.csv>` | SfM登録済みカメラ姿勢から時刻付き軌跡CSVを作成 | なし |
| `python infer.py <candidates.json> --path/--lap ... --out <dir>` | 複数周の軌跡から通過順・向きを推定し、手元動画付き確認HTMLを生成 | なし |
| `python course.py measure / draft / build <json> --out <dir>` | 三角測量、`reviewed-*.json` から `course.json` 雛形作成、コースJSON検証と3Dプレビュー生成 | なし |
| `python veloci.py catalog / check / install / verify ...` | Windows版 VelociDrone への安全なローカル1件登録（公式インポート機能ではありません） | なし |

---

## English quick start

Download the attached ZIP from the newest [Public Preview](https://github.com/fumimatsu/fpv-course-kit/releases) and follow the README inside that ZIP.

Open this folder in Codex and ask **“Use $reconstruct-fpv-course to run the example and check the direction of the lower gate. Then inventory my local survey in private/.”** The CLI also works independently with any agent or terminal.

Use Python 3.11 or 3.12. From the repository root, choose the commands for your platform. Substitute `python3.11` for `python3.12` if needed.

```sh
# macOS / Linux (Python 3.12)
python3.12 -m venv .venv
source .venv/bin/activate
```

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies (`requirements.txt` for core, or `requirements-all.txt` for gate detection and raw DVR localization too). Run the following once per new output directory. If activation is unavailable on Windows, replace `python` with `.\.venv\Scripts\python.exe` after setup.

```sh
python -m pip install -r requirements.txt
python pipeline.py doctor
python course.py measure examples/survey.json --out build/survey
python course.py build examples/course.json --path examples/flight.csv --out build/demo
python -m unittest discover -s tests -v
```

Open **build/demo/index.html** in a desktop browser. Drag to rotate, use Side to separate the upper and lower gate, then click Under to seek to 1.53 s. Expect **pass** and six crossings. Change the Under normal to `[0,0,1]` in a copy and rebuild into another folder. Expect **review** with a reverse warning. The demo uses synthetic data only.

On Apple Silicon, the Python 3.11 and 3.12 tests passed locally. Safari playback, view changes and seeking were checked with the bundled demo. Use `open -a Safari build/demo/index.html` on macOS.

Without a recording, run `python simulate.py examples/course.json --laps 3 --out build/simulation` and open `build/simulation/index.html`. The viewer marks completed crossings and times each A-to-A lap after Entry. A [synthetic flight](docs/format.md#synthetic-flight) tests a proposed route only. Check warnings before relying on any clearance estimates.

Already have a trained PLY? Skip training and open the local survey page:

```sh
python existing.py private/course.ply --out build/model-survey
```

To measure a real course, see [input formats and examples](docs/format.md). Generated HTML embeds coordinates and the supplied path; treat it as private until reviewed. CLI programs work offline after installation. Using an AI agent may send selected context to its provider. Check your workspace and recording permissions.

---

## Status & license

Early preview. Prefer 360 capture. Phone-only reconstruction is experimental. Includes a Spirula Studio adapter, [gate review](docs/gates.md), a repository skill and an optional [local VelociDrone installer](docs/veloci.md) for compatible Windows profiles. No simulator binaries. Independent community project. No affiliation with Spirula Studio, VelociDrone or OpenAI.

[MIT](LICENSE) applies to this kit and its synthetic fixtures. Third-party applications, user footage and dependencies retain their own terms.
