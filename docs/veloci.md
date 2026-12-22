# VelociDrone で飛ばす / Fly a local track

[Skyloop の設計図](../examples/skyloop.json)と[模擬2周](../examples/skyloop.csv)は架空の教材です。手元の動画やゲームのデータは配布物に含めません。Python環境は [README](../README.md) を参照。

## まずプレビュー

```powershell
python course.py build examples/skyloop.json --path examples/skyloop.csv --out build/skyloop
```

ブラウザで build/skyloop/index.html を開き、上面で順番、側面で上下の余裕を確認します。水色のスタート → オレンジの上段 → 奥で折り返して水色の下段 → 紫 → ピンク → スタート。計時面5枚で、最初のスタート通過を含め2周で11回です。模擬ラインの合格はゲーム内の計時や実機の通過を保証しません。

## 自分の会場に置き換える

Skyloop は Windows 版でパイロットが飛行と計時を確認済みです。他の会場では個別に試走してください。[学習済み3DGSがある場合](existing.md)は撮影を省略できます。

1. 360度撮影を推奨。現地映像から支柱の根元や内側の角を拾い、離れた複数の実測距離で縮尺を確認します。風で動く布の外縁や設営前の図面は位置の根拠にしません。座標はメートル、Y上向き。[入力仕様](format.md) と [DVR照合](dvr.md) を参照。
2. **立体交差・多段ゲート区間**では開口中心、通過方向、上方向を段ごとに測ります。上段を抜けた後、折り返してブリッジ下から連続ゲートに入る例では、下段の向きを構造物の長辺から決めると誤ります。DVRの手前と奥の位置差で法線の符号を確認し、枠の角から角度を決めます。水平開口では面に沿った up を指定します。共有の骨組みは blocks と beams で一度だけ組み、各開口に kind=plane の計時面を置けば二重の梁を防げます。
3. **フラッグ周回・平面区間**では旗の根元と飛ぶ側を別々に確認します。flags は支柱と布だけを生成します。回り込む側の空間に計時面を置き、逆側や帰路で誤通過しないか確認します。白線からの換算は実測まで暫定です。外周フェンス、観客席、看板は最後に追加し、追加前後で同じ軌跡を照合します。
4. **計時と発進**は gates 配列順です。最初の周だけの導入ゲート数を entry_count に指定し、その次を周回の始終点にします。expected は検査用の全通過列で、ゲームの順番は変えません。発進台は表面の白線分も含めて start の高さを合わせます。実際に発進し、最初の計時、逆方向の誤判定、2周目の誘導、リセット後の位置を確認してください。
5. **部品の軸**は発進グリッド90の前がローカル+X、計時面88の通過が−X、上が+Zです。計時面の原点は下辺中央、倍率は [1,幅/2,高さ/2]。通常ブロックはY、PolyCubeはZが高さです。Kitが設計座標から発進方向を+Zに合わせ、グリッドを Empty Scene Day の X=−81.88、Z=64.82 に配置します。高さは保持し、丸める前に軌跡も同時変換します。設計図側にこの移動を加える必要はありません。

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
python veloci.py install examples/skyloop.json --path examples/skyloop.csv --name FPVKit_Skyloop --confirm FPVKit_Skyloop --out private/skyloop-backup
python veloci.py verify examples/skyloop.json --path examples/skyloop.csv --name FPVKit_Skyloop
```

Single Player → Change Track → search for **FPVKit_Skyloop** → Enter → FLY. Fly through cyan, orange upper, reverse through cyan lower, purple, pink and cyan again. Test a second lap. If Controller Error appears, check your transmitter connection and stick assignments.

### 復旧と配布 / Recovery and sharing

登録途中で止まったら、再実行の前に verify と request.json、receipt.json を確認します。登録後のゲーム内編集でも照合結果が変わります。取り消しはゲーム内で新規コースだけを削除します。破損が疑われる場合はゲームを閉じ、現在のDBと付随する -wal、-shm を別に保全し、保存時点以降の変更を失わないよう復旧を相談してください。

Remove only the new track in the game. If recovery is needed, close the game and preserve the current database and sidecars. Restoring the full backup can discard later edits. Keep all profile files and receipts private. Share your own project JSON and permitted CSV, or use the game's Track Manager export and import for .trk files. Renaming layout.json will not work. The Kit does not upload tracks.

### AIへの依頼例

> private/ の360度映像とDVRから、通過順と向きの根拠を示してコースを作って。上下ゲートと旗の回り込みを重点的に確認し、計時面と外観を分けて組んでください。プレビューと veloci.py check まで進め、未確定箇所とゲーム内での試走項目を報告してください。登録は確認後に新規名で1件だけ、公開はしないでください。
