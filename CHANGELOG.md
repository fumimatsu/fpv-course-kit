# 変更履歴

[配布済みのZIP](https://github.com/fumimatsu/fpv-course-kit/releases) と開発中の変更を分けて記載します。ZIPを使う場合は同梱のREADMEを参照してください。

## [v0.3.0](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.3.0) — 2026-12-25

- Micro のゲートごとに標準判定と開口寸法への自動拡縮を選べます。角丸の NewBeeDroneSquare（777）にも対応しました。

## [v0.2.0](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.2.0) — 2026-12-25

- Windows 用の `--micro-parts` で丸・四角ゲート、旗、発進台に標準部品を指定できます。Web の検査は置換前の近似形状です。
- 下書きの `--entry-count` と Web の発進専用・計測開始表示を追加。発進と周回で重なる判定を検査時に分離します。
- [Micro の例](examples/micro-course.json) と [部品指定](examples/micro-stock.json) を追加。外側の矩形通過を必須にする設定と、従来のポール専用判定との違いを README に記載しました。
- Windows の Unity 6 版でコース登録と Hummingbird RS での読み込みを確認しました。ゲーム内での全判定の検証は未完了です。

## [v0.1.1](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.1.1) — 2026-12-23

Windows 版 VelociDrone のスラロームや折り返しで、標準のポール専用判定を選べるようになりました。従来の矩形判定が既定です。

- **使い方**　`veloci.py check`、`install`、`verify` に同じ `--native-poles examples/native-poles.json` を指定します。設定例では `Turn` のみを専用部品に切り替えます。
- **確認範囲**　Windows の Unity 6 版で、4か所を置き換えたコースの新規登録、読み戻し、Hummingbird RS でのスタート画面表示を確認しました。
- **制約**　ゲームへの登録は非公式で、専用判定は実験機能です。Web プレビューと自動検査は従来の矩形を使います。専用部品が反応する高さ・距離・逆側での挙動は試走で確認してください。

## [v0.1.0](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.1.0) — 2026-12-22

初の正式版です。Windows・macOS・Linux での測量、コース生成、飛行軌跡の検査、3Dプレビューを対象とします。

- **preview.5 からの変更**　プログラムと同梱デモは同じです。[PR #6](https://github.com/fumimatsu/fpv-course-kit/pull/6) で正式版とプレビュー版の[配布手順](docs/releases.md)を分け、[ZIPの照合と新規導入チェック](docs/fresh-install.md)を追加しました。
- **確認範囲**　3 OS で Python 3.11・3.12 の自動テストを実施。Apple Silicon Mac では合成PLYからのゲート検出とコース生成、Safari での上下段の表示、旗付きコースの2周と模擬飛行の3周を確認しました。実会場の縮尺や検出精度は個別に確認してください。
- **Windows 専用の非公式連携**　[VelociDrone の Unity 6 版（6000.3.26f1）](docs/veloci.md) で Skyloop と Skyloop Flags の登録・照合とパイロットによる飛行を確認しました。旗の逆側・範囲外でのゲーム内判定は未確認です。
- **実験機能**　[スマホ単独での復元・GoPro MAXの直接変換・単眼魚眼](docs/video.md) と [生DVR測位](docs/raw-dvr.md) は引き続き実験段階です。

## [v0.1.0-preview.5](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.1.0-preview.5)

- [発進台の縮小](README.md#小型機向けに発進台を縮小する) を追加。既定の大きさは従来どおりです。[PR #5](https://github.com/fumimatsu/fpv-course-kit/pull/5)
- [室内の復元](docs/indoor-scan.md) を追加。色付きPLYから装飾候補を抽出し、範囲指定でLED門・大型画面・客席の標準部品を生成できます。
- [通過判定と装飾の検査](docs/format.md#6-venue-review) を追加。正面図で判定漏れを確認でき、ポール、上越え、経路と装飾の余裕を検査できます。
- [Unity 6 版の登録後照合と旗の通過範囲](docs/veloci.md) に対応。旗付きの架空コースを追加しました。

## [v0.1.0-preview.4](https://github.com/fumimatsu/fpv-course-kit/releases/tag/v0.1.0-preview.4)

- PR [#2](https://github.com/fumimatsu/fpv-course-kit/pull/2)・[#3](https://github.com/fumimatsu/fpv-course-kit/pull/3)・[#4](https://github.com/fumimatsu/fpv-course-kit/pull/4) で、導入案内、候補が出ない場合の診断、縮尺と配布ZIPの検査を改善しました。
