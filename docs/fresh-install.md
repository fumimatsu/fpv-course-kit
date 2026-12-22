# 別PCでの新規導入チェック

目的は開発PCの設定や手元のファイルを使わずに、配布ZIPだけで初回のコース生成と検査ができるか確かめることです。末尾の記録欄をコピーし、未実施の項目は未確認のまま残してください。

## 1. 受け取りと展開

1. 別PCに配布ZIPを用意します。公開後は[Releases](https://github.com/fumimatsu/fpv-course-kit/releases)の対象版のAssetsから取得します。公開前は担当者が用意した候補ZIPを使い、ファイル名・対象コミット・期待するSHA-256を受け取ります。以下のファイル名は正式版の例です。
2. 次のいずれかで計算した64桁の値を、リリース担当者のビルドログまたは配布された値と比較します。不一致なら実行せず、取得元と版を確認します。

```powershell
# Windows PowerShell
Get-FileHash .\fpv-course-kit-v0.1.0.zip -Algorithm SHA256
```

```sh
# macOS（Linuxでは sha256sum）
shasum -a 256 fpv-course-kit-v0.1.0.zip
```

3. 空の作業フォルダに展開し、README.md のある `fpv-course-kit` に移動します。既存のcheckoutや仮想環境、素材は持ち込みません。隠しフォルダを含め `.agents/skills/reconstruct-fpv-course/SKILL.md` と `.claude/skills/reconstruct-fpv-course/SKILL.md`、`simulate.py` を確認します。
4. インストール前に `examples/demo.html` をブラウザで開きます。Sideで上下段を確認し、Underで1.53秒へ移動、Playで再生、次の要確認でTurnの上端不足30 cmが表示されれば合格です。

## 2. 新しいPython環境

Python 3.11または3.12を使用します。パッケージの初回取得には通常インターネットが必要です。基本検証にGit、Node.js、GPU、Spirula、VelociDroneは不要です。

```powershell
# Windows PowerShell。python --version で対象版を確認してから続行
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

PowerShellで有効化が制限されている場合は、実行ポリシーを変更せず、以降の `python` を `.\.venv\Scripts\python.exe` に置き換えます。

```sh
# macOS / Linux。3.11の場合は python3.11 を使用
python3.12 -m venv .venv
source .venv/bin/activate
```

```sh
python -c "import sys; print(sys.executable); assert sys.prefix != sys.base_prefix"
python -m pip install -r requirements.txt
python -m pip check
python pipeline.py doctor
```

実行ファイルが今回の `.venv` 内にあり、依存関係に問題がなく、`capabilities.core_survey_and_course` が true なら次へ進みます。GPUやゲーム、追加ライブラリの項目は未導入なら false で構いません。

## 3. 基本検証

展開したルートで実行します。再検査時は新しい出力先を使います。

```sh
python course.py measure examples/survey.json --out build/survey
python course.py build examples/course.json --path examples/flight.csv --review examples/pass-review.json --veloci-placement --out build/timing
python course.py build examples/skyloop-flags.json --path examples/skyloop.csv --out build/flags
python simulate.py examples/course.json --laps 3 --out build/simulation
```

| 確認先 | 合格の目安 |
|---|---|
| build/survey | 測量がエラーなく終了 |
| build/timing/index.html と report.json | 経路は pass、6通過。5面中2面を検査。Under は covered、Turn は review（上端不足30 cm）。判定漏れを示すための意図的な警告です |
| build/flags/index.html | 模擬2周で17通過。旗の左右と順番を[図面の設定](veloci.md)と照合 |
| build/simulation/report.json | synthetic が true、status が pass、laps が3件。index.html と synthetic-flight.csv も生成 |

## 4. 配布担当者の追加検証

全機能のPython依存関係と Node.js 22 を使います。基本検証と分けて結果を記録します。

```sh
python -m pip install -r requirements-all.txt
python -m pip check
python -m unittest discover -s tests -v
node --version
node tests/viewer.mjs examples/demo.html
```

テストの失敗・エラーがなく、デモ検査で OK を確認します。スキップは理由と件数を残します。自動テストの合格だけでゲームの動作確認済みとはしません。

## 5. Windows版VelociDroneの任意検証

通常の初回確認はここまでで完了です。ゲーム連携も試す場合は、互換性のあるWindows版を一度起動してプロファイルを作成し、完全終了してから次を実行します。ここでは登録しません。

```sh
python veloci.py catalog
python veloci.py check examples/skyloop-flags.json --path examples/skyloop.csv --name FPVKit_Skyloop_Flags
```

カタログ、保存先、名前の空き、経路の結果を確認します。実登録は所有者の同意がある場合に限り、[登録・バックアップ・照合手順](veloci.md)に従います。既存コースを上書きせず、新規名で登録し、verify の結果とゲーム内での発進・旗通過・2周目の計時を別々に記録します。DBや登録控えは共有しません。

## 検証記録（コピー用）

- 実施日・担当・区分（候補／タグ／公開後）
- 版・コミット・ZIP名・SHA-256照合結果
- OS・CPUアーキテクチャ・Python・ブラウザ・Node.jsの各版
- 開発環境を引き継いでいない別PCか
- 同梱デモ／最小構成／測量／判定漏れ／旗／模擬3周の結果
- 全依存のテスト件数・スキップ・Web検査
- 任意のゲーム版・読取検査／実登録／発進／計時の結果
- 不合格または未確認の項目・再現コマンド・最初のエラー・次の対応（ユーザー名、個人パス、認証情報は除外）
