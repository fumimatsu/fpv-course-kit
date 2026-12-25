# VelociDrone で飛ばす / Fly a local track

[Skyloop の設計図](../examples/skyloop.json)と[模擬2周](../examples/skyloop.csv)は架空の教材です。手元の動画やゲームのデータは配布物に含めません。Python環境は [README](../README.md) を参照。

## まずプレビュー

```powershell
python course.py build examples/skyloop.json --path examples/skyloop.csv --out build/skyloop
```

ブラウザで build/skyloop/index.html を開き、上面で順番、側面で上下の余裕を確認します。水色のスタート → オレンジの上段 → 奥で折り返して水色の下段 → 紫 → ピンク → スタート。計時面5枚で、最初のスタート通過を含め2周で11回です。模擬ラインの合格はゲーム内の計時や実機の通過を保証しません。

## Skyloop Flags（旗の通過順と範囲）

[8面版](../examples/skyloop-flags.json) は5面版の配置を保ち、下段の次にオレンジ旗の右、紫旗の左、ピンクゲートの次に水色旗の左を通ります。左右は進行方向を向いたパイロットが通る側です。スタートとピンクの両脇の旗は枠の判定を共用します。

| 順番 | 旗 | 進行方向 | 通る側 | 竿からの横距離 | 根元からの高さ |
|---|---|---|---|---|---|
| 4 | OrangeFlag | +X | 右 | 0.4〜5.6 m | 0〜3.6 m |
| 5 | PurpleFlag | +X | 左 | 0.4〜4.4 m | 0〜3.6 m |
| 8 | CyanFlag | −X | 左 | 0.4〜5.6 m | 0〜3.6 m |

```powershell
python course.py build examples/skyloop-flags.json --path examples/skyloop.csv --out build/skyloop-flags
python veloci.py check examples/skyloop-flags.json --path examples/skyloop.csv --name FPVKit_Skyloop_Flags
```

模擬2周は17回通過。ゲーム内ではエディターの判定表示で向きと幅を確認し、正規ルートでの計時、逆側・範囲外・逆走・旗飛ばしで次へ進まないことをそれぞれ試します。模擬軌跡とゲームでの試走を区別してください。

## 自分の会場に置き換える

Skyloop は Windows 版でパイロットが飛行と計時を確認済みです。他の会場では個別に試走してください。[学習済み3DGSがある場合](existing.md)は撮影を省略できます。

1. 360度撮影を推奨。現地映像から支柱の根元や内側の角を拾い、離れた複数の実測距離で縮尺を確認します。風で動く布の外縁や設営前の図面は位置の根拠にしません。座標はメートル、Y上向き。[入力仕様](format.md) と [DVR照合](dvr.md) を参照。
2. **立体交差・多段ゲート区間**では開口中心、通過方向、上方向を段ごとに測ります。上段を抜けた後、折り返してブリッジ下から連続ゲートに入る例では、下段の向きを構造物の長辺から決めると誤ります。DVRの手前と奥の位置差で法線の符号を確認し、枠の角から角度を決めます。水平開口では面に沿った up を指定します。共有の骨組みは blocks と beams で一度だけ組み、各開口に kind=plane の計時面を置けば二重の梁を防げます。
3. **フラッグ周回・平面区間**では旗の根元と飛ぶ側を別々に確認します。flags は支柱と布だけを生成します。gates に kind=flag を追加して通る側と範囲を指定し、逆側や帰路で誤通過しないか確認します。白線からの換算は実測まで暫定です。外周フェンス、観客席、看板は最後に追加し、追加前後で同じ軌跡を照合します。
4. **計時と発進**は gates 配列順です。最初の周だけの導入ゲート数を entry_count に指定し、その次を周回の始終点にします。expected は検査用の全通過列で、ゲームの順番は変えません。発進台は表面の白線分も含めて start の高さを合わせます。実際に発進し、最初の計時、逆方向の誤判定、2周目の誘導、リセット後の位置を確認してください。
5. **部品の軸**は発進グリッド90の前がローカル+X、計時面88の通過が−X、上が+Zです。計時面の原点は下辺中央、倍率は [1,幅/2,高さ/2]。通常ブロックはY、PolyCubeはZが高さです。Kitが設計座標から発進方向を+Zに合わせ、グリッドを Empty Scene Day の X=−81.88、Z=64.82 に配置します。高さは保持し、丸める前に軌跡も同時変換します。設計図側にこの移動を加える必要はありません。

## Unity 6 版での確認範囲

Windows 版 6000.3.26f1 の環境で25部品のカタログを確認し、Skyloop と Skyloop Flags を別々に登録・照合しました。両コースでパイロットが飛行を確認しています。旗の逆側や範囲外などのゲーム内判定は未確認です。キットが登録するのは標準部品で組んだコースです。PLY は測量に利用し、背景として登録しません。

Skyloop の CSV は模擬飛行です。登録例の --allow-unverified はそのために指定します。実測データを検証する際は付けません。

verify の sha256 は生成したデータ、saved_sha256 は保存されている文字列のハッシュです。byte_identical が false でも JSON の空白・キー順や回転の4成分すべての符号反転（同じ姿勢）だけなら照合に成功します。rotation_sign_flips はこの反転の件数です。部品の順序、座標、倍率、計時設定などの差はエラーになります。登録直後の内部検査は引き続き完全一致を要求します。

## Windows の任意登録 / Optional Windows install

互換性のあるWindows版のローカル保存DBに新規コースを1件追加する非公式ツールです。ゲームを一度起動して自分のプロファイルを作り、完全終了してください。登録中は起動しないでください。既定はユーザーフォルダー下の AppData/LocalLow/velocidrone/velocidrone。別の場所なら各コマンドに `--profile "フォルダー"` を付けます。settings.db と user数字.db が1つ必要です。複数候補、部品や形式の不一致があれば停止し、他のDBを移動せずプレビューを利用してください。

Close the game first. These two commands only inspect your local catalog and proposed placement. Supply the original project JSON, plus --points if needed. The adapter targets compatible Windows profiles and may stop after a game update.

```powershell
python veloci.py catalog
python veloci.py check examples/skyloop.json --path examples/skyloop.csv --name FPVKit_Skyloop
```

表示された保存先と検査結果を確認し、新規登録するときだけ次を実行します。保存DB全体のコピー用に空き容量を確保してください。バックアップ先には未作成のフォルダーを指定します。軌跡なしのエディタ確認に限り、リスクを確認して --path の代わりに --allow-unverified を指定できます。`simulate.py` の模擬軌跡は実際の通過順の根拠にならないため、install では --path に加えて --allow-unverified も必要で、控えに `"synthetic": true` と残ります。複数周のCSVには `--laps 周回数` を付けます。

Only run install if you want one new local favourite. It backs up the user database to a new private directory. Verify before editing in game. Existing tracks are never replaced. A path from `simulate.py` also needs `--allow-unverified` and is recorded as `"synthetic": true` in the receipt. Add `--laps N` for a multi-lap path.

```powershell
python veloci.py install examples/skyloop.json --path examples/skyloop.csv --name FPVKit_Skyloop --confirm FPVKit_Skyloop --allow-unverified --out private/skyloop-backup
python veloci.py verify examples/skyloop.json --path examples/skyloop.csv --name FPVKit_Skyloop
```

Single Player → Change Track → search for **FPVKit_Skyloop** → Enter → FLY. Fly through cyan, orange upper, reverse through cyan lower, purple, pink and cyan again. Test a second lap. If Controller Error appears, check your transmitter connection and stick assignments.

### 復旧と配布 / Recovery and sharing

登録途中で止まったら、再実行の前に verify と request.json、receipt.json を確認します。登録後のゲーム内編集でも照合結果が変わります。取り消しはゲーム内で新規コースだけを削除します。破損が疑われる場合はゲームを閉じ、現在のDBと付随する -wal、-shm を別に保全し、保存時点以降の変更を失わないよう復旧を相談してください。

Remove only the new track in the game. If recovery is needed, close the game and preserve the current database and sidecars. Restoring the full backup can discard later edits. Keep all profile files and receipts private. Share your own project JSON and permitted CSV, or use the game's Track Manager export and import for .trk files. Renaming layout.json will not work. The Kit does not upload tracks.

### AIへの依頼例

> private/ の360度映像とDVRから、通過順と向きの根拠を示してコースを作って。上下ゲートと旗の回り込みを重点的に確認し、計時面と外観を分けて組んでください。プレビューと veloci.py check まで進め、未確定箇所とゲーム内での試走項目を報告してください。登録は確認後に新規名で1件だけ、公開はしないでください。

### ポール専用判定の試験（Windows / BlankCanvas）

通常は矩形です。次のように `--native-poles` で検査ルールを明示した場合だけ、passes に pole がある面を DefaultInvisibleFlagPole（2231）に置換します。まずゲームを終了し、読み取り専用の検査で対象を確認します。

```sh
python veloci.py check examples/course.json --path examples/flight.csv --native-poles examples/native-poles.json --name FPVKit_PoleTest
```

- install と verify でも同じ引数を使います。新規名・バックアップ・模擬経路の扱いは通常の登録手順に従います。
- 直立した柱の下端を基準とし、通過側へローカル −X を向けます。倍率は既存コースの保存例に合わせて各軸100倍です。向きとゲーム内の有効範囲は試走で確認してください。
- range_m と height_m は検査用の矩形を照合する値です。専用部品にこの制限は書き込まれません。Web表示と screening は矩形での事前検査です。逆側、上端、帰路、連続するポールの順序を実際に確認してください。
- 周回計測面、指定範囲が不足した矩形、柱が特定できない指定は拒否します。bars の上越え判定や装飾は変更しません。検査項目は [入力仕様](format.md) を参照してください。

## Micro 用の標準部品

```sh
python veloci.py check examples/course.json --path examples/flight.csv --micro-parts examples/micro-parts.json --name FPVKit_MicroTest
```

[部品指定](format.md)は check・install・verify で同じものを渡します。使う部品だけ ID・名称・種類を照合します。通常は外観を barriers に配置して計時面を維持します。[標準判定の例](../examples/micro-native.json) で `timing` に `native` を指定したゲートは gates に直接配置します。通過順は維持します。`check` の `micro.frames` に各ゲートの指定寸法、倍率、換算後の開口と外寸が出ます。Web 表示と接触検査は元の近似形状を使います。標準部品のメッシュと発進位置はゲームで確認してください。例は置換の書式確認用で、元の大きな判定面を自動で縮める機能はありません。
