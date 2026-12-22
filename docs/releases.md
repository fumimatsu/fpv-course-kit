# 配布ZIPの作成と公開

[Distribution ZIP](../.github/workflows/preview.yml) はPRと配布タグで動きます。GitHubへの権限は読み取り専用です。タグをpushすると検証用の成果物ができ、Releaseの公開は別操作です。

| イベント | Actionsの成果物 | 配布ファイルの例 | 公開区分 |
|---|---|---|---|
| Pull request | なし。展開テストのみ | コミットSHAで一時作成 | 公開しない |
| 正式版 `vX.Y.Z` | `release-zip` | `fpv-course-kit-v0.1.0.zip` | 通常のRelease |
| プレビュー `vX.Y.Z-preview.N` | `preview-zip` | `fpv-course-kit-v0.1.0-preview.6.zip` | Pre-release |

各番号は半角数字です。先頭ゼロを付けず、既存タグを再利用しません。RC、任意の接尾辞、ブランチへのpushからは配布ZIPを作りません。

## 1. リリース候補の確認

- 対象PRの **Test** と **Distribution ZIP** を確認し、レビュー後に main へマージします。正式版では README の日英の見出し、ダウンロード案内、Status、CHANGELOG の版番号と確認範囲を更新します。実験機能と非公式のWindows登録は対応範囲を分けます。
- main の対象コミットで Test の各OSとPythonが合格していることを確認します。公開前の予行ではリポジトリ直下で次を実行し、[別PCの検証票](fresh-install.md) を使います。これはローカルの確認用でタグの作成や公開は行いません。

```sh
git status --short
git rev-parse HEAD
git archive --format=zip --prefix=fpv-course-kit/ -o fpv-course-kit-candidate.zip HEAD
```

## 2. タグと配布物の確認

1. 公開を決めたコミットに表の形式で新しいタグを付け、そのタグだけをpushします。タグの **Test** と **Distribution ZIP** の両方が合格するまで公開を待ちます。
2. タグのActions実行から表の成果物をダウンロードします。ブラウザから取得した場合は外側のZIPを展開します。配布するのは中の `fpv-course-kit-v….zip` です。GitHubの自動生成したSource codeや外側のZIPとは区別してください。
3. 同梱の `.zip.sha256` とビルドログのSHA-256を照合し、配布ZIPのハッシュも確認します。Linuxでは同じ場所で `sha256sum -c <ファイル名>.zip.sha256` を実行できます。Windows・macOSの手順は検証票にあります。
4. タグの配布ZIPを対象に別PCで新規導入を確認します。予行から差分がある場合は変更箇所も再確認します。個人の撮影素材、DB、実コースの出力が混入していないことも確認します。

## 3. 公開と再取得

既存タグを選び、表の公開区分を確認します。導入手順はタグ固定の README にリンクし、配布ZIPとチェックサムを添付します。リリースノートに実際に確認したOS・ゲーム版、既知の制約を記載します。

公開後は未ログインで配布ZIPを再取得し、ビルドログとSHA-256を再照合します。新しいフォルダで[別PCの検証票](fresh-install.md)の基本検証と配布担当者向けの追加検証を再実行します。差異があれば配布を止め、原因を記録し、新しい版で修正します。
