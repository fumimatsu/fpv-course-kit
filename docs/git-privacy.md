# Git privacy / 開発者向け

利用やコース作成だけなら設定不要です。GitHubに送信する場合は、各PCの新しいクローンで次を実行します。下のアドレスは GitHub Settings → Emails に表示される自分の noreply アドレスに置き換えます。Pythonは常設のものを使います。

```sh
python git_privacy.py install 12345+YOUR_LOGIN@users.noreply.github.com
python git_privacy.py check HEAD
```

This sets user.email in this clone and installs local pre-commit, commit-msg and pre-push checks. Repeat on every clone and after changing Python or updating the guard. Existing custom hooks are not overwritten. To integrate manually, invoke git_privacy.py with the hook name, forwarding Git arguments and standard input. Use a full clone. For annotated releases check the tag itself, e.g. `python git_privacy.py check refs/tags/vX.Y.Z`.

The checks cover author, committer, annotated tagger and email-like text in the messages of outgoing history. They accept GitHub noreply identities and local placeholders. They do not scan file contents or remove previous exposures. Review staged files separately. GitHub Actions detects problems after upload. Also enable both privacy options in [GitHub email settings](https://github.com/settings/emails).

旧履歴の混入を避けるため、履歴修正前のクローンから push・merge しないでください。作業中の変更は旧フォルダーに残し、新しく clone した側に必要なファイル差分だけを移して再コミットします。以前のタグや Bundle はプッシュしません。Git フックは clone で自動導入されません。既存のフックを利用中の場合は手動で統合してください。
