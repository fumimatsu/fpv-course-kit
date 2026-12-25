# FPV Course Kit v0.3.0

[正式版 ZIP をダウンロード / Download v0.3.0](https://github.com/fumimatsu/fpv-course-kit/releases/download/v0.3.0/fpv-course-kit-v0.3.0.zip) · [SHA-256](https://github.com/fumimatsu/fpv-course-kit/releases/download/v0.3.0/fpv-course-kit-v0.3.0.zip.sha256) · [変更履歴](CHANGELOG.md) · [Codex Skill](.agents/skills/reconstruct-fpv-course/SKILL.md)

`fpv-course-kit-v0.3.0.zip` を展開し、`fpv-course-kit` フォルダ内の README に沿って進めてください。まずは `examples/demo.html` をブラウザで開くだけで、上下段の通過と周回を確認できます。[新規導入とハッシュの確認](docs/fresh-install.md) · [配布担当者向け手順](docs/releases.md)

**正式版の対象**は Windows・macOS・Linux での測量、コース生成、飛行軌跡の検査、3Dプレビューです。学習済みPLYまたは360度映像からの復元を推奨します。実寸と通過順は現地の資料で確認してください。

[VelociDrone への登録](docs/veloci.md) は Windows 専用の非公式機能です。[スマホ単独での復元・GoPro MAXの直接変換・単眼魚眼](docs/video.md) と [生DVR測位](docs/raw-dvr.md) は実験機能です。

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

#### 小型機向けに発進台を縮小する

小型機のコースで標準の発進グリッドが最初のゲートに重なる場合は、コースJSONの `start` に `grid_scale` を追加します。[Skyloop](examples/skyloop.json) の例では、元の位置と向きを保ったまま各辺を20%にします。

```json
{
  "start": {
    "position": [0, 0.16, -10],
    "forward": [0, 0, 1],
    "grid_scale": 0.2
  }
}
```

- 指定範囲は数値の `0.01`〜`1`。省略時は `1`（原寸）です。上の例は `start` 部分の抜粋です。自分のコースでは `position` と `forward` をそのまま使ってください。
- 縮小対象は VelociDrone の標準発進グリッド（部品90）のみです。別途 `blocks` で作った台や白線の寸法、ゲートの判定範囲は変わりません。
- Webプレビューと接触検査では標準グリッドを扱いません。登録前に `layout.json` の `barriers[0].trans.scale` が例では `[20,20,20]` になることを確認し、登録後はゲーム内で発進時とリセット時の位置を確認してください。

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

### 通過判定を正面から検査する / Timing coverage

[同梱デモ](examples/demo.html) をローカルで開き、**次の要確認** → **Turn** を確認してください。ポールの左側を高さ 3.30 m まで通れる設計に対し、実際の判定は 3.00 m まで。上端の **30 cm（面積の9.09%）** が黄色で示されます。デモの軌跡は全ゲートを通るので、経路の結果は `pass` のままです。

```sh
python course.py build examples/course.json --path examples/flight.csv --review examples/pass-review.json --veloci-placement --out build/timing
```

`build/timing/index.html` の **正面図** で、進入側から見た判定範囲を選べます。緑は重なり、黄は判定漏れ、赤は必要範囲の外にも反応する部分です。

| 検査対象 | 用意するもの | 確認できること |
|---|---|---|
| 閉じた枠・多角形ゲート | 標準の `frame`、または計時面に沿う連番の梁 | 開口のどこが判定から漏れるか、枠外まで反応するか |
| スラローム・ターンポール | [検査用JSON](examples/pass-review.json) に支柱ID、進行方向から見た左右、軸からの距離、根元からの高さ | 逆側へのはみ出しと上下左右の不足。ポールより高い範囲も指定可能 |
| 上越え | 上桟と天井の部品ID、両端の余白、桟の上に確保する高さ | 上桟から天井下面まで必要な範囲を覆うか |

`report.json` の `timing_checks` は飛行記録なしでも出ます。デモで検査できるのは5面のうち **Under** と **Turn** の2面です。`unchecked` は基準形状やルールがなく未検査の面です。面積の比較に梁の太さや機体半径は含みません。`--veloci-placement` は登録時と同じ座標変換をローカルで試すオプションです。ゲームのDBや判定面は書き換えません。[検査ルールと上越えの設定例](docs/format.md#6-venue-review)

### Micro 部品と発進・外回りの設定

[架空コース](examples/micro-course.json) では、発進後に **Entry → A（計測開始）→ Over → Under → Turn（ポールの外側）→ A** の順で飛びます。2周目は Over から繰り返します。次の順で設定すると、出口から内側に切り込むショートカットも検査できます。

#### 1. 初回だけ通る面を先に決める

コース図で発進台と計測ゲートを区別し、初回だけ回る旗の指定側に透明な面を置きます。[設定例](examples/micro-course.json) では `gates` の先頭が Entry、2番目が A で、ルート直下の `entry_count` は `1` です。Entry だけに `lap1only` が付き、A が周回の始点・終点になります。初回専用面がなければ 0 です。

レビュー済みの通過順から作るときは、先頭に発進用の通過点を含めて次を実行します。

```sh
python course.py draft reviewed-passes.json --entry-count 1 --kind frame --out build/draft-micro
```

先頭の1面は透明な `plane` になります。発進台は仮配置なので `start.position` と `start.forward` を実際の位置・向きに直します。発進時に旗のすぐ横も有効にするには、旗寄りの端から壁側まで面を広げます。周回用と重なる場合は [発進と計測の分離](docs/format.md#発進と計測の分離) も確認してください。

#### 2. ゲートの外側を必須にする

上段と下段だけを並べると、ポールの内側を通っても次へ進めます。外回りが必要な場合は、**上段 → 外側の透明面 → 下段** のように `gates` に1面挟みます。下段から上段へ戻る場合も同様です。その場で上下を折り返すだけなら追加しません。

例の Turn は支柱 Flag（X=3.35、Z=5）の外側に置いた矩形です。機体が面を横切る向きが `normal`、`opening` は幅と高さの全長（m）です。

```json
{"id":"Turn","kind":"plane","center":[5,1.5,5],"normal":[0,0,-1],"opening":[3,3]}
```

進行方向 −Z から見た左側（+X）を通ります。判定は X=3.50〜6.50 m、床上 0〜3 m です。[検査ルール](examples/native-poles.json) の `side` は進行方向基準、`range_m` は支柱軸からの距離、`height_m` は根元からの高さです。別の通路まで覆わないようにします。

```sh
python course.py build examples/micro-course.json --path examples/flight.csv --review examples/native-poles.json --out build/micro
```

`build/micro/index.html` で発進専用 Entry、計測開始 A、Turn の範囲を確認します。例では A・Under・Turn の3面が `covered`、Entry・Over は輪郭検査の対象外です。実コースでは正規の2周と外側を省いた経路を別々に検査し、後者で通過順の警告が出ることを確認してください。**検査用 JSON だけでは面は増えません。** 標準のポール専用部品に変換する場合は次節の `--native-poles` を使います。

#### 3. 標準の Micro 部品を割り当てる（Windows）

[部品指定 JSON](examples/micro-stock.json) のキーをコース内の ID に合わせます。下記は等倍での概寸です。

| 対象 | 標準部品 | 配置の基準 |
|---|---|---|
| 丸ゲート A | BetaFPVCircle | 外径79 cm、内径47 cm。開口中心 |
| 四角ゲート Under | WhoopDecalGate | 外幅61 cm、内幅46 cm。開口中心 |
| 角丸ゲート | NewBeeDroneSquare | 外寸約75.6 × 78.3 cm、中央の内寸約49.4 × 52.6 cm。開口中心 |
| 旗 Banner | BetaFPVFlag | 高さ1.37 m。竿の根元と布の向き |
| 発進台 | MicroStartGrid | `start.grid_scale`、例では0.40倍 |

```json
{
  "grid": "MicroStartGrid",
  "gates": {
    "A": {"part":"BetaFPVCircle","scale":1},
    "Under": {"part":"WhoopDecalGate","scale":1}
  },
  "flags": {"Banner":{"part":"BetaFPVFlag","scale":1}}
}
```

ゲームを終了して、まず読み取り専用の検査を行います。

```sh
python veloci.py check examples/micro-course.json --path examples/flight.csv --micro-parts examples/micro-stock.json --name FPVKit_MicroDemo
```

[登録・照合](docs/veloci.md) の `install` と `verify` にも同じ `--micro-parts` を渡します。置換対象は frame の枠、plane と同じ ID の全 beams・blocks、指定した旗と発進台です。無関係な装飾には別 ID を付けます。既定では透明な判定面の寸法・順番を維持します。丸枠の四隅、台の高さ、リセット後の視界、実際の判定はゲーム内で確認してください。Web は近似形状を表示します。

#### 4. 標準ゲート自身で計測し、実測した開口に合わせる（v0.3.0）

コースの `opening` に、枠の内側を中央で測った「幅・高さ」をメートルで入力します。丸なら両方に同じ直径を入れます。次に [部品指定 JSON](examples/micro-native.json) で、通過 ID ごとに倍率と計測方法を指定します。

```json
{
  "gates": {
    "A": {"part": "BetaFPVCircle", "fit": "opening", "timing": "native"},
    "Under": {"part": "NewBeeDroneSquare", "fit": "opening", "timing": "native"}
  }
}
```

- **計測**　`"timing": "native"` で標準ゲートを直接計測に使います。同じ場所の透明判定と外観用の重複は残りません。通過順、計測開始・終了、発進直後だけの判定は維持します。省略時は従来どおり矩形判定です。上越えや外回りは別 ID のまま残せます。
- **寸法**　`"fit": "opening"` は開口中心に合わせて横と縦を個別に拡縮し、奥行きは等倍にします。倍率を固定する場合は代わりに `"scale": 0.99` のように指定します。倍率固定でも標準判定を選べます。
- **対象**　BetaFPVCircle（771）、NewBeeDroneSquare（777）、WhoopDecalGate（3413）。旗・発進台は前節の指定を使います。

```sh
python veloci.py check examples/micro-course.json --path examples/flight.csv --micro-parts examples/micro-native.json --name FPVKit_NativeDemo
```

`micro.native_gates` に対象 ID が並びます。`micro.frames` の `opening_m`（換算後の内寸）と `outer_m`（外寸）を確認してください。例えば角丸ゲートに `"opening": [0.66, 0.66]` を指定すると横1.34倍・縦1.25倍、内寸約66.2 × 65.8 cm、外寸約101 × 98 cmです。床や隣の枠と干渉する場合はコース側で位置を調整してください。

**開口とゲーム内の通過判定は別です。** 寸法はレース用モデルから測った概算です。Web と CSV の検査は元のコース形状を使います。実際の反応範囲、角丸の隅、逆走、リセット位置はゲームで確認してください。[登録・照合手順](docs/veloci.md) でも同じ JSON を指定します。

### ポール専用判定を試す（Windows・Unity 6 版）

**v0.1.1 で追加した実験機能です。** スラロームや折り返しで、支柱の指定側を回る判定を試せます。見た目の支柱と通過順はそのままです。

| 比較項目 | 従来の矩形判定（既定） | ポール専用判定（`--native-poles`） |
|---|---|---|
| ゲーム内の部品 | `DefaultSquare`（88） | `DefaultInvisibleFlagPole`（2231） |
| 配置 | 計時面の下辺中央を基準に、指定した幅と高さの矩形を置く | 直立した支柱の下端に置き、通過側に合わせて向きを決める |
| 選び方 | 通過させる幅や高さを明示したいとき | 支柱を回る動きをゲーム標準のポール判定で試したいとき |
| Web での確認 | 矩形と必要範囲の重なりを表示 | 同じ矩形で事前検査。専用部品の反応距離・高さはゲームで確認 |

**例として、付属コースの `Turn` だけを置き換えます。** [設定ファイル](examples/native-poles.json) の `passes` のキーは計時面の ID、`pole` は支柱の ID です。`side` は進行方向から見て機体が通る側です。

```json
{
  "passes": {
    "Turn": {"pole":"Flag","side":"left","range_m":[0.15,3.15],"height_m":[0,3.0]}
  }
}
```

この例では支柱の左側、軸から 0.15〜3.15 m、根元から高さ 0〜3.0 m を従来の矩形が覆うか検査します。**この数値は専用部品の有効範囲を設定しません。** 上のデモで要求した高さ 3.30 m のままでは 30 cm 不足して変換が止まります。実コースでその高さが必要なら、先に計時面を広げてください。

VelociDrone を終了し、まず読み取り専用の `check` で出力の `native_poles` に対象と通過側が正しく並ぶか確認します。

```sh
python veloci.py check examples/course.json --path examples/flight.csv --native-poles examples/native-poles.json --name FPVKit_PoleTest
```

- 指定ファイルで `pole` を持つ面がすべて対象です。置き換えたい面だけを書きます。上越え判定や、オプションを省いたコースは従来どおりです。
- [登録手順](docs/veloci.md) に沿って新しい名前とバックアップ先を指定し、`install` と `verify` にも同じ `--native-poles examples/native-poles.json` を付けます。
- 試走では通常の高さで順番が進むか、支柱の上端より高いラインでも反応するか、逆側や折り返しの帰路で誤反応しないかを矩形版と比べます。ゲーム内の反応範囲と左右の解釈は試走で確認してください。

### 3DGSから室内装飾を作る / Indoor reconstruction

水平・縮尺を合わせた色付きPLYを使います。初めに [座標と縮尺](docs/existing.md) を確認してください。下の範囲は例です。床を Y ≈ 0 m とし、壁に軸を合わせてから X最小・Z最小・X最大・Z最大をメートルで指定します。

```sh
python indoor_scan.py hall.ply --calibration calibration.json --yaw 0 --bounds -5 -8 17 12 --out build/scan
python indoor_scan.py hall.ply --calibration calibration.json --yaw 0 --bounds -5 -8 17 12 --course bare.json --ids candidate-ids.json --out build/selected
```

1. 1行目で床・天井・壁面を推定し、青い天井枠、白色灯、吊り照明、天板、座席などの候補を抽出します。
2. `build/scan/index.html` の室内・天井・床を切り替え、種類を選んで **選択中の候補を保存**。ダウンロードした `candidate-ids.json` を作業フォルダへ置きます。個別に除外する場合は一覧から該当IDを取り除きます。
3. 同じPLY・範囲・向きで2行目を実行します。`bare.json` は同じ座標系の装飾追加前のコースです。出力の `course.json` と `review.json` で経路との余裕を確認します。

**LEDトンネル・大型ビジョン・窓側客席** は、[探索範囲と構造の種類](docs/indoor-scan.md) を `regions.json` で指定して半自動で組めます。

```sh
python venue_features.py hall.ply calibration.json regions.json build/structures --bounds -5 -8 17 12 --yaw 0
```

門の左右柱と上辺、画面外周、客席の仕切り間隔や座面の高さを `features.json` に、標準部品の配置案を `blocks.json` に出します。必要な部品をコースの `blocks` 配列に加え、既存装飾との重複を確認してください。外壁の厚さ、家具の形、発光部の配色は近似です。画面の映像や3DGSそのものは登録しません。

#### PLYなしで装飾と経路の余裕を試す

```sh
python furnish.py examples/course.json examples/indoor-anchors.json --out build/hall
python course.py build build/hall/course.json --path examples/flight.csv --review build/hall/review.json --veloci-placement --out build/hall-preview
```

[手指定の配置例](examples/indoor-anchors.json) から実況卓、ボックス席、吊り照明、LED門を作ります。**室内装飾** でグループを選ぶと最接近時刻へ移動します。標準部品には当たり判定があります。`report.json` の `decor` で軌跡から機体半径を引いた余裕を確認してください。既存のポール・上越えルールも検査するときは `passes` と `decor` を同じ検査用JSONにまとめます。出力先には毎回新しいフォルダを指定してください。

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
| `python veloci.py catalog / check / install / verify ...` | Windows版 VelociDrone への非公式のローカル登録（バックアップ後に新規1件を追加） | なし |

---

## English quick start

Download the [v0.3.0 release ZIP](https://github.com/fumimatsu/fpv-course-kit/releases/download/v0.3.0/fpv-course-kit-v0.3.0.zip), [verify its SHA-256](docs/fresh-install.md) and extract it. Open `examples/demo.html` in a desktop browser to try the demo before installing Python. Follow the README inside the extracted `fpv-course-kit` folder.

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

For indoor PLY scans and stock scenery, see [indoor reconstruction](docs/indoor-scan.md). In the bundled demo, open the front view for Turn to see a 30 cm gap above the timing plane. [Timing and clearance rules](docs/format.md#6-venue-review) are checked separately from the flight result.

## Status & license

**v0.3.0 is a stable minor release.** Select native timing and automatic opening fit per Micro gate with [micro-native.json](examples/micro-native.json). Use `--entry-count` when drafting to separate launch-only passes from lap timing. For mandatory outside turns, insert a timing plane on the required side of the pole. The Windows adapter supports stock Micro parts via `--micro-parts` and experimental pole timing via `--native-poles`. Rectangular timing remains the default and is used for preview checks. It covers surveying, course generation, flight path checks and 3D previews on Windows, macOS and Linux. Start with a trained PLY or 360° footage. Phone-only reconstruction, direct GoPro MAX conversion, single-fisheye input and raw DVR localization are experimental.

The optional [local VelociDrone installer](docs/veloci.md) is unofficial and Windows-only. Pilots flew Skyloop and Skyloop Flags on the Windows Unity 6 build (6000.3.26f1). In-game timing on the wrong side of a flag or outside its range remains unverified.

This independent community project includes no simulator binaries and has no affiliation with Spirula Studio, VelociDrone or OpenAI.

[MIT](LICENSE) applies to this kit and its synthetic fixtures. Third-party applications, user footage and dependencies retain their own terms.
