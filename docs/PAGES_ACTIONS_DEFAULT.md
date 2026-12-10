# GitHub Pages：GitHub Actionsを標準の公開方式にする

新規Webアプリは、GitHub Pagesでの公開を本人が対象Repoを指定して承認した場合、Sourceを **GitHub Actions** (REST build_type=workflow) とする。branch方式を新規の既定としない。RepoのPublic化とPages公開は別承認。Private案件、既存公開方式の移行、カスタムドメイン変更は別判断。

## 承認後の初期化（新規の静的スターター）
1. 公開対象とRepo ID、可視性、default branch、公開物の範囲を確認。
2. render_starter.py の --visibility public --pages-approved で通常4ファイルに .github/workflows/pages.yml を追加生成。既存初期化済みRepoならテンプレートからworkflowだけをPRで追加し、READMEやアプリを上書きしない。公開物は初期状態では明示された index.html だけ。画像、CSS、JS、ビルド成果物は個別の公開用allowlist/出力ディレクトリに追加する。全Repoをartifactにしない。
3. workflowをdefault branchへ統合し、対象commitをレビューする。Pagesが未設定なら初回pushはスキップする。未承認状態でenablementしない。
4. **クラウド標準経路**：App FactoryのActions → Configure approved Pages source → Run workflow。管理者が main から、承認済みPublic Repoのowner/slug/ID/レビュー済みHEAD/公開確認OWNER/REPOを指定する。専用environment af-pages-admin に対象Repo限定の AF_PAGES_ADMIN_TOKEN を事前設定する（未設定のまま実行しない）。保護設定・資格情報の登録は別承認で管理者が行い、未確認状態を設定済みと報告しない。入力は公開ログに載ってよいものだけ。Factory所有者・mainに限定し、作成専用PATは使用しない。設定後はSourceの読戻しを行う。環境設定が未完・権限不足なら停止する。

代替の管理者CLI経路：Pages/Administration write と Contents read を持つ対象Repo限定の承認済み資格情報で以下を実行。Repo作成専用PATは使わない。環境変数 AF_PAGES_ADMIN_TOKEN は利用者の管理環境で設定し、チャットやソースへ貼らない。

```
python scripts/configure_pages_actions.py --owner OWNER --repo SLUG --repo-id ID --commit REVIEWED_DEFAULT_HEAD --approve-publication OWNER/SLUG
```

新規はPOST build_type=workflow、設定済みはGETのみ、既存legacyは明示の移行承認と --allow-legacy-switch がある時だけPUT。再GETで build_type=workflow を照合。設定成功とデプロイ成功は別。権限がないときは失敗を明示し、権限のある接続または管理者実行へ引き継ぐ。資格情報の権限拡大を自動で行わない。

5. 初回はActionsのDeploy GitHub Pagesをdefault branchで実行（既存の承認済み Actions操作経路を使う）。以降のdefault branchへのpushで自動デプロイ。github-pages environmentのbranch保護も確認。CI・デプロイrun・実URLのブラウザ確認を区別。API helperはdispatchしない。

GitHub公式: https://docs.github.com/en/rest/pages/pages および https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site 。本PRはオフライン模擬APIで検証、実Repoの設定変更・公開は行わない。Basic別Repoの同期は別工程。
