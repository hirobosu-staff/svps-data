# Shadowverse Premier Series 26-27 選手データ

Xフォロワー数・YouTube登録者数・配信時間・視聴時間・動画本数・PS戦績を毎日自動取得し、
GitHub Pagesで折れ線グラフとして公開するためのリポジトリ一式です。表示側（`site/`）は
順位表・貢献度・チーム戦績・選手一覧・配信ランキング・選手詳細・通算成績・節別結果・比較・BEYONDのページ構成（ナビは9項目、
選手詳細は各ページの選手名リンク経由）で、単にデータを溜めるだけでなく表示まで一体になっています。

svlabo.jp由来のデータ（節別詳細 `battle_details.csv`、ランクマッチのリーダーボード `svlabo_leaderboards.csv`）は
どちらも毎日自動取得します（リーダーボードは2026-11-04に自動化しましたが、2026-11-17 の修正までは毎日失敗していました。下の「ランクマッチのリーダーボードの自動取得について」参照）。

## 構成

```
svps-tracker/
├── .github/workflows/daily-update.yml   毎日実行されるGitHub Actions（スクレイピング〜データ更新〜Pages公開）
├── .github/workflows/deploy-pages.yml   site/やdata/history.csv・players.csv・player_images.jsonを
│                                          pushした時だけ動く、スクレイピングを伴わない即時デプロイ用ワークフロー
├── .github/workflows/live-poll.yml      約5時間45分ずつ連続で動き、2分おきに配信中の同接を記録する（コミットはしない。
│                                          詳細は「配信中の同接の記録について」）
├── scripts/
│   ├── common.py               共通処理（選手マスタ読み込み、CSV書き出しなど）
│   ├── scrape_reference.py     shadowverse-reference.com から 配信関連 を取得（取得元が2026年10月中旬に更新停止したため、
│   │                             2026-11-04 に自動実行から外した。Xフォロワー数は2026-10-28に scrape_x.py へ移行済み）
│   ├── scrape_x.py             FxTwitter API（api.fxtwitter.com、無料・認証不要）から Xフォロワー数 を取得（毎日自動）
│   ├── scrape_streams.py       YouTube のライブアーカイブを1本ずつ取得し data/streams.json に貯める（毎日自動、APIキー不要。
│   │                             詳細は「配信分析について」参照）
│   ├── scrape_ps_results.py    ps.shadowverse-wb.com から PS戦績（個人） を取得（毎日自動）
│   ├── scrape_youtube.py       各選手のYouTubeチャンネル登録者数を取得（毎日自動、API/スクレイピング併用）
│   ├── scrape_player_images.py ps.shadowverse-wb.comから選手写真を取得（毎日自動。既にある選手はスキップ）
│   ├── scrape_result.py        チーム順位（result.json）を公式サイトの試合スコアから集計（毎日自動。詳細は「チーム順位について」参照）
│   ├── scrape_schedule.py      シーズン全体の日程（schedule.csv）を公式サイトから取得（毎日自動。詳細は「日程について」参照）
│   ├── scrape_svlabo.py        svlabo.jp から ランクマッチ最高順位・レート を取得（★自動実行からは除外。手動で使う用に残してあるだけ）
│   ├── scrape_svlabo_ranks.py  svlabo.jp の tmpRanks から data/svlabo_leaderboards.csv を毎日まるごと作り直す（毎日自動。実際に動くのは2026-11-17の修正以降）
│   ├── scrape_uploads.py       YouTube の投稿動画（ライブ以外）の再生数を data/uploads.json に毎日取り直す（貢献度用。YouTube Data API）
│   ├── scrape_bilibili.py      Bilibili の投稿動画の再生数を data/bilibili_videos.json に毎日取り直す（貢献度用。キー不要）
│   ├── scrape_twitch_summary.py TwitchTracker の公開API（直近30日の集計）を data/twitch_summary.json に毎日記録する
│   ├── scrape_vision.py        Shadowverse Vision のページの集計と出演カレンダーを data/vision_channels.json・vision_events.json に毎日記録する
│   ├── import_twitchtracker.py TwitchTracker の配信一覧ページ（保存したHTML）から data/twitch_streams.json に取り込む（手動）
│   ├── fit_twitch_conversion.py Twitch の平均同接・配信時間を再生数に換算する式を data/twitch_conversion.json に書く（手動）
│   ├── team_activity.py        貢献度の「チーム活動」「チーム横断」の元データを、配信・チーム公式YouTube・手入力から集める
│   ├── scrape_team_channels.py 各チームの公式YouTubeの動画・配信を data/team_videos.json に毎日取り直す
│   ├── other_streams.py        Twitch・Bilibili の配信を streams.json と同じ形に直す（build_site_data.py / build_contribution.py が使う）
│   ├── poll_live.py            配信中の同接（Shadowverse Vision の配信状況API）を記録する（live-poll.yml から実行）
│   ├── merge_live_sessions.py  poll_live.py の記録を data/live_sessions/YYYY-MM.json に取り込む（毎日自動）
│   ├── build_contribution.py   貢献度を毎日の取得データ＋data/contribution_manual.json から計算し contribution.json を作る（公開時）
│   ├── build_site_data.py      公開時に、ページが読む小さな集計済みファイルを作る（Pagesのビルド時に実行。詳細は「ページの読み込みの軽量化について」）
│   ├── scrape_svlabo_battle_details.py  svlabo.jpの「N節 試合詳細結果＆配信時間指定URL」記事を取り込む
│   │                             （毎日自動。カテゴリページを巡回して新しい節の記事を自動発見する。
│   │                              未実施の記事はスキップする。詳細は「節別詳細について」参照）
│   ├── update_history.py       上記のスナップショットを data/history.csv に統合
│   └── requirements.txt
├── data/
│   ├── players.csv             選手マスタ（8チーム37名。youtube_url/twitch_url/ps_slugを保持。
│   │                            詳細は「players.csvについて」参照）
│   ├── result.json             チーム順位（毎日自動取得。詳細は「チーム順位について」参照）
│   ├── history.csv              蓄積される日次データ（ロング形式。followers/youtube_subscribers/
│   │                             stream_duration/watch_time/video_view_count/video_upload_count/
│   │                             cr_*系のみ。PS戦績はここには入らない。下記参照）
│   ├── match_results.csv       PS公式戦の個人試合結果（1試合1行。詳細は「試合結果について」参照）
│   ├── player_images.json      選手名→写真パスのマッピング（scrape_player_images.pyが自動生成）
│   ├── svlabo_leaderboards.csv  svlabo.jpの全ユーザー分のランクマッチ上位（毎日自動更新。scrape_svlabo_ranks.py）
│   │                             （period, class, rank, team_tag, player_name, rating の列。history.csvとは別管理・自動更新はされない。
│   │                             compare.htmlの「BEYOND回数」列とbeyond.htmlが参照する）
│   ├── schedule.csv            シーズン全体の日程（毎日自動更新。14節56ROUND分の日付・時刻・
│   │                             対戦カード・スコア。詳細は「日程について」参照）
│   ├── battle_details.csv      svlabo.jpの節別記事から取り込んだ試合詳細（毎日自動更新。
│   │                             使用/未使用クラス・配信URL付き。詳細は「節別詳細について」参照）
│   ├── streams.json            YouTube ライブアーカイブ1本ごとのタイトル・開始/終了時刻・配信時間・再生数
│   │                             （毎日自動更新。1配信1行のJSON。詳細は「配信分析について」参照）
│   └── snapshots/               日次の生スクレイピング結果（デバッグ用、実行のたびに増える）
└── site/                        表示用ページ。ページごとにファイルを分けており、今後ページを
    ├── style.css                  増やしたり構成を変えたりしやすい作りにしてある
    ├── common.js                共通ロジック（データ読み込み・CSVパース・指標ラベル・アバター表示・
    │                             クラスアイコン表示など）
    ├── index.html               順位表（トップページ）。上部に「次の節」パネル、その下にチーム順位表。
    │                             チームをクリックすると選手カードが展開されるアコーディオン形式
    ├── contribution.html        貢献度（37選手の貢献度ランキングとチーム別平均のグラフ。ナビは順位表の右）
    ├── contribution.js          貢献度のグラフと選手詳細の「貢献度」欄の描画（値は data/contribution.json。
    │                             公開時に scripts/build_contribution.py が毎日計算する）。contribution.htmlとplayer.htmlが使う
    ├── team.html                チーム戦績（チームごとに14節分の結果を1行ずつ並べ、行を開くとバトル内訳を表示。
    │                             ?team=CR で直接開ける。詳細は「チーム戦績について」参照）
    ├── team-stats.js            チーム戦績の集計（節ごとの行・バトル内訳・選手別・クラス別・先後・チームバトルの担当）。
    │                             team.html と team-card.html が使う（2026-12-22〜）
    ├── team-summary.html        チーム成績のまとめ画像（チーム戦績の「成績を画像で見る」から入る。順位表と各チームの成績を
    │                             canvas で PNG にする。1枚ずつ保存、または全9枚をZIPで保存。?team=CR / ?team=standings）
    ├── team-card.html           チーム成績の画像の詳細版（まとめ画像にチームバトルの担当デッキの一覧と担当の列を足したもの）
    ├── team-card.js             上の2ページの画像の描画（drawTeamSummary / drawTeamCard / drawStandingsCard）とZIPの作成。
    │                             詳細は「チーム戦績について」参照
    ├── players.html             選手一覧（37人をフラットに表示。チーム絞り込みチップが主、名前検索が従。
    │                             カードから選手詳細へ飛ぶ。詳細は「選手一覧について」参照）
    ├── player.html              選手詳細（写真・現在値・X/YouTubeへのリンク・折れ線グラフ、
    │                             ?name=選手名 で表示選手を切替。下部に「貢献度」（点数の計算内訳・
    │                             ランクマッチの記録・出典。#contribution で直接開ける）と「配信分析」）
    ├── stream-analysis.js       選手詳細の「配信分析」（data/streams.jsonを読む。player.htmlだけが使う）
    ├── streams.html             配信ランキング（ナビは選手一覧の右）。月（または2026年6月〜の通算）ごとに、
    │                             チームランキング（合計再生数・配信本数・配信時間・平均再生数。見出しで並び替え）、
    │                             選手別ランキング（全選手、またはチームを選べばその所属選手。合計・本数・時間・平均・
    │                             1本あたり再生数の中央値で並び替え）、再生数の多い配信の上位50本（全体またはチーム内）、
    │                             投稿動画ランキング（チーム別・選手別の動画とショートの再生数と本数、動画ごとの上位50本）。
    │                             ?month=2026-10&team=MRG で直接開ける（month=all は通算）
    ├── ranking.html             旧ランキングページ。比較の「表で比較」と役割が重複していたため廃止し、
    │                             compare.htmlへ転送するだけのリダイレクトスタブになっている
    ├── rounds.html              通算成績（全選手のリーダーボード＋個人の対戦履歴。
    │                             ?name=選手名で個人成績を直接表示。旧URL rounds.html?view=sections は
    │                             sections.htmlへ転送する）
    ├── sections.html            節別結果（節ごとのROUND/BATTLE詳細・使用/未使用クラス・配信リンク。
    │                             以前はrounds.html内のページ内タブだったが、利用頻度が高いためナビ第1階層に独立）
    ├── matches.html             旧URL互換用のリダイレクトスタブ（クエリ文字列を保ったままrounds.htmlに転送するだけ）
    ├── compare.html             比較（「グラフで比較」＝選手を選んで指標の推移を折れ線で重ねる、
    │                             「表で比較」＝全選手を12列のソート可能な一覧表にまとめたもの。
    │                             期間セレクタと直近30日の増減列を持つ。詳細は「比較の表について」参照）
    ├── beyond.html              BEYOND（data/svlabo_leaderboards.csvの全ユーザーランクマッチ
    │                             リーダーボード。PS出場選手・アマチュアを区別せず全掲載者が対象。
    │                             「クラス別」＝期間×クラスで絞り込んだ順位表、
    │                             「全クラス合算TOP100」＝各選手のその期間内での最高レート
    │                             （クラス問わず）で並べ直したTOP100。期間・チーム・選手名検索で
    │                             絞り込める。PS出場選手の行はplayer.htmlへのリンクになる。
    │                             「BEYOND数」＝1期間で100位以内に入ったクラス数で並べたTOP100
    │                             （同数は平均順位順）と、7クラス全部入った「全ビヨンド経験者」の一覧）
    ├── images/players/          ダウンロードした選手写真（scrape_player_images.pyが生成、初回pushには含まれない）
    ├── images/teams/            8チームの公式ロゴ画像（提供されたPNG。common.jsのteamLogoHTML()が参照）
    └── images/classes/          シャドバのクラスアイコン（ユーザー提供のSVG、8種）
```

## 【重要】既存リポジトリを更新するときの注意

`data/history.csv` / `data/match_results.csv` / `data/player_images.json` / `data/snapshots/` /
`site/images/players/` は、GitHub Actionsが日々の実行で書き込んでいく実データです。
そのため**このzipには含めていません**（コードだけのzipです）。

以前のバージョンではこれらを空のプレースホルダーとして同梱していましたが、それを
「リポジトリを一度空にしてから丸ごと差し替える」という手順と組み合わせたことで、
運用中のリポジトリの実データ（フォロワー数・登録者数の推移、選手写真、試合結果など）を
複数回消してしまいました。同じ事故を防ぐため、今後は次の手順にしてください。

**2回目以降の更新手順（データを消さない方法）**:

1. リポジトリを一度も消さない（`git rm -r .`や、フォルダの中身を全部消してから貼り付ける、
   といった操作はしない）
2. 代わりに、zipを展開した中の以下のファイル・フォルダだけを、既存のローカルリポジトリの
   同じ場所に上書きコピーする（Explorer上で「置き換える」を選ぶ形でOK。存在しないファイルは
   何も起きないので安全）:
   - `.github/`
   - `scripts/`
   - `site/`（このzipには`site/images/players/`は含まれていないので、既存の選手写真は
     上書きされずそのまま残る）
   - `README.md`
   - `data/players.csv`
3. `data/history.csv` / `data/match_results.csv` / `data/player_images.json` /
   `data/snapshots/` / `data/result.json` / `data/battle_details.csv` / `data/schedule.csv` /
   `data/streams.json` / `data/svlabo_leaderboards.csv`（2026-11-04から毎日自動更新） には一切触れない・
   コピー対象に含めない
   （`battle_details.csv`は以前は手動運用でしたが、カテゴリ巡回による自動取得に変わったため
   **Actionsが日々書き込む実データ側に移りました**。古いzipの内容で上書きすると取り込み済みの節が消えます）
4. コミット→push

このzipの中に無いファイルは、コピー元に存在しないのでコピー先（あなたのリポジトリ）に
何の影響も与えません。**「まず全部消す」という操作さえしなければ、既存データは自動的に守られます。**

## セットアップ手順

1. このフォルダの中身を、あなたのGitHubリポジトリのルートにそのままコピーしてpushする
2. リポジトリの Settings → Pages → Source を「GitHub Actions」に設定する
3. Actionsタブで `Daily stats update` を一度 `Run workflow`（手動実行）して、正常に動くか確認する
4. 以降は毎日 22:00 JST に自動実行される（`.github/workflows/daily-update.yml` の cron で変更可能）
5. 公開URLは `https://<ユーザー名>.github.io/<リポジトリ名>/` になる

`daily-update.yml`は`schedule`と`workflow_dispatch`（手動実行）でしか動かないため、`site/`配下（表示用ページ）だけを直してpushしても、それだけではPagesは更新されない。この用途のために`deploy-pages.yml`を用意しており、`site/**`または`data/history.csv`・`data/players.csv`のpushをトリガーに、スクレイピングを挟まずサイトだけを即座に再デプロイする。

認証について: pushやPages公開は GitHub Actions が自動発行する `GITHUB_TOKEN` を使うので、
リポジトリのSecretsなどにあなた自身のトークンを登録する必要はありません
（workflow内の `permissions: contents: write / pages: write / id-token: write` だけで完結します）。
ただし、YouTube登録者数を1万人超でも端数まで正確に取得したい場合だけ、別途YouTube Data APIキーが
必要です（後述の「YouTube Data APIキーの取得方法」参照）。このキーはあなた自身がGoogleで発行し、
GitHubリポジトリのSecretsに直接登録するものなので、Claude側やこのチャット上でキーを
やり取りすることはありません。キーを登録しなくても`scrape_youtube.py`は動作しますが、その場合は
チャンネルページのスクレイピングにフォールバックするため、1万人超のチャンネルは概算値になります
（詳細は「YouTube Data APIキーの取得方法」末尾およびYouTube登録者数の既知の制約を参照）。

## YouTube Data APIキーの取得方法

登録者数を1万人未満まで含めて正確な数字で取得するため、YouTubeチャンネルページの
スクレイピングではなく公式のYouTube Data API v3を使っています。無料枠（1日10,000ユニット）
の範囲内で十分足ります（登録者数は1日1ユニット、配信分析の `scrape_streams.py` も初回約100ユニット・
以降は1日数ユニット）。配信分析（配信1本ごとの日時・再生数）はこのキーが無いと取れません。

1. https://console.cloud.google.com/ にアクセスし、適当な名前で新しいプロジェクトを作成する
2. 「APIとサービス」→「ライブラリ」で「YouTube Data API v3」を検索し、有効にする
3. 「APIとサービス」→「認証情報」→「認証情報を作成」→「APIキー」でキーを発行する
   （必要なら「APIの制限」で YouTube Data API v3 のみに絞っておくと安全）
4. あなたのGitHubリポジトリの Settings → Secrets and variables → Actions →
   「New repository secret」で、Name: `YOUTUBE_API_KEY` / Secret: 発行したキー を登録する
5. これで `daily-update.yml` の `scrape_youtube.py` ステップが自動的にこのSecretを読み込みます

このキーを設定していない場合や、キーが無効・クォータ超過などでAPI呼び出しそのものが失敗した場合は、
`scrape_youtube.py` は自動的に旧来のチャンネルページスクレイピング方式にフォールバックします
（エラーにはならず、登録者数の取得自体がスキップされることはありません）。ただしフォールバック時は
登録者数が概ね1万人を超えるチャンネル（12チャンネル）はYouTube側の表示自体が「1.35万人」のように
丸められるため、端数までの正確な数字は取れません（なお API 経由でも上3桁に丸められた値しか返らないことが
2026-11 に分かりました。「既知の制約・注意点」の YouTube登録者数の項を参照）。
その日どちらの方式で取得されたかは `data/snapshots/youtube_*.json`（history.csv取り込み前の
生データ）の各行の `via`（"api" または "scrape"）フィールドで確認できます。

## なぜGitHub Actions方式にしたか

Cowork（Claude）側のスケジュール機能で毎日実行することも技術的には可能ですが、その場合
「GitHubに公開する」ためには結局GitHubへのpush用トークンをClaude側の実行環境に渡す必要があります。
認証情報をチャット上でやり取りしたり、外部の実行環境に持たせたりするのは避けたい方式のため、
スクレイピング〜データ更新〜コミット〜Pages公開まで**すべてGitHubのインフラ内で完結する**
GitHub Actions方式を採用しています。Claude側では初期セットアップ（このリポジトリ一式の作成）だけを行いました。

## ランクマッチのリーダーボードの自動取得について（scrape_svlabo_ranks.py）

2026-11-04 から、`svlabo_leaderboards.csv` を毎日自動で作り直しています。svlabo の
「CRランキングまとめ」（`blog-entry-1608.html`）が読み込んでいるデータファイル
`https://blog-imgs-NNN.fc2.com/d/u/e/duesemi/rank_YYMMDD.js`（ファイル名の日付とサーバー番号は更新のたびに変わる）を
ページから見つけて取得し、その中の `tmpRanks`（期間名ごとの `{cls, rank, rate, name}` の配列）を読みます。

2026-11-04〜11-16 は毎日失敗していました（`continue-on-error` のため Actions 全体は成功表示）。原因は2つで、
どちらも実ファイルで確かめずに作ったためです。
1. JS ファイルは BOM 付き UTF-16 なのに UTF-8 として読んでいた（`decode_js()` で判定するよう修正）。
2. JS ファイル内の変数名は `tmpRanks` で、`rankData` はページ側でそれを移した変数だった（両方を探すよう修正）。

- JS は**実行せず**、テキストから `tmpRanks = {...}` を切り出して JSON として読みます（第三者のコードを Actions で動かさないため）。
- `cls` は 1=エルフ〜7=ネメシス、`name` は「TAG｜名前」の形で、最初の「｜」でチームタグと名前に分けます。
- svlabo は過去の期間も後から修正するので、追記ではなく毎回まるごと作り直します。
- 期間が10未満、または期間×クラスのどれかが80行未満なら取得失敗とみなし、既存のCSVを残します。
- 名前に含まれるカンマは全角に置き換えます（サイト側のCSV読み込みがカンマを区切りとしか扱わないため）。
- 取得した JS の URL・期間・行数は `data/snapshots/svlabo_ranks_{日付}.json` に残ります。

以下は、手動運用にしていた当時の経緯です（`scrape_svlabo.py` は別物で、今も自動実行には入っていません）。

### 手動運用にしていた当時の理由

svlabo.jp由来のデータのうち、節別詳細（`battle_details.csv`）はカテゴリページを巡回して
毎日自動取得しています。手動運用のままだったのはランクマッチのリーダーボード
（`svlabo_leaderboards.csv`、`scrape_svlabo.py`）だけです。こちらは当初、毎日自動取得→
毎月1日のみ自動取得、と段階的に自動化しようとしていましたが、以下の理由で自動化対象から外しました。

- 元々ランクマッチの最高順位は月1回程度しか動かないデータで、頻繁な自動更新の必要性が薄い
- 3サイトの中で唯一FC2側のボット検知に引っかかり、User-Agent偽装等の対策が必要だった
  （個人運営のFC2ブログなので、今後も同様の検知強化が入るリスクがある）
- テーブルの区切り文字（タブか改行か）が実際に動かすまで分からず、他の2サイトより
  デバッグに時間がかかった
- 取得したデータをそのまま使うのではなく手元で加工したい、という利用イメージだったため、
  自動でhistory.csvに混ぜ込む設計自体が過剰だった

`scripts/scrape_svlabo.py` 自体は動作する状態で残してあります。使いたくなったら
`cd scripts && python scrape_svlabo.py && python update_history.py` を手元やActionsの
手動実行で叩けば、今まで通り `data/history.csv` に取り込めます。使わないなら
`scripts/scrape_svlabo.py` を削除しても他のスクリプトには影響しません。

### 選手名の表記ゆれについて（NAME_ALIASES）

`data/svlabo_leaderboards.csv`はsvlabo.jp側の表記をそのまま持っているため、`data/players.csv`
の選手名と完全一致しないケースがあります（例: `Chappy` → svlabo.jp側は`Chappy_ttv`、
`ぱんさく` → svlabo.jp側は`さくさくぱんだ`。どちらも`team_tag=RID`で本人と確認済み）。

このズレは`site/common.js`の`NAME_ALIASES`にマッピングを追記することで吸収しています。
`compare.html`の「BEYOND回数」列はこの対応表と`normalizeName()`
（全角/半角スペース除去+小文字化。`scripts/common.py`の`normalize_name()`と同じ考え方）
を経由して選手を突き合わせているため、多少の表記ゆれなら自動的に吸収されます。
それでも一致しない新しいケースが見つかったら`NAME_ALIASES`に追記してください。

### 対戦成績について（match_results.csv・battle_details.csv / rounds.html・sections.html）

対戦まわりは主語が違う2つのページに分けています。

- **通算成績**（`rounds.html`）… 主語は「選手」。誰が何勝何敗で通算成績はどうか。
  `?name=選手名` でその選手個人の対戦履歴を表示します。データ元は`match_results.csv`。
- **節別結果**（`sections.html`）… 主語は「試合」。第N節のROUND1で誰がどのクラスを使い、
  何を登録して使わなかったか、配信のどこから見られるか。データ元は`battle_details.csv`。

一時期この2つを`rounds.html`のページ内タブ（「通算成績」「節別に見る」ボタン）にまとめて
いましたが、節別結果はナビから2階層下に埋もれる割に利用頻度が高かったため、ナビの第1階層に
独立させました。旧URL`rounds.html?view=sections`は`sections.html`へ自動転送します。

さらに古い`matches.html`は、旧URL（`matches.html`、`matches.html?name=選手名`）を共有・
ブックマークしている人のために、クエリ文字列を保ったまま`rounds.html`へ転送するだけの
リダイレクトスタブとして残してあります。

#### 通算成績・個人の対戦履歴（match_results.csv）

PS公式戦の個人成績（勝敗・獲得ポイント・使用クラス・対戦相手）は、以前は history.csv に
`ps_win`/`ps_point`として1ラウンドごとの値を記録していましたが、以下の理由で
`data/match_results.csv`という別ファイルに分離しました。

- ラウンド単位の勝敗（0/1）や獲得ポイント（0/1）は、そもそも折れ線グラフにする意味がない
- 「その時点の期間だけのランキング」を出しても、通算の強さを表さず紛らわしい
  （実際に「ある1ラウンドの獲得ポイントだけでランキングされる」という問題が起きていた）
- 見せたいのは「通算成績」と「いつ・誰と・何のクラスで戦ったか」という試合単位の情報

`match_results.csv`のスキーマ:

| 列 | 内容 |
|---|---|
| section | 節番号（1〜14） |
| half | `前半` / `後半`（第3節のように1日開催で分かれていない節は空） |
| round_no | その節（前半/後半）の中でのROUND番号 |
| battle_no | そのROUNDの中でのBATTLE番号 |
| round | 試合の開催日（例: `2026-07-22`） |
| date | この試合を最後に観測した日（スクレイピング日。参考情報） |
| team_tag / player_name | 選手側のチーム・選手名 |
| class | 選手が使用したクラス |
| result | `WIN` / `LOSE` |
| point | 獲得ポイント（勝ちなら1、負けなら0） |
| opponent_team_tag / opponent_name / opponent_class | 対戦相手のチーム・選手名・使用クラス |

重複排除のキーは `(section, half, round_no, battle_no, player_name)` です（`date`は含めません）。
同じ消化済み試合は毎日のスクレイピングで繰り返し観測されるので、`date`をキーに含めると
実行のたびに「別の試合」として重複記録されてしまうためです。

> 以前はキーが `(round, player_name)` で、`round`は試合日時の文字列でした。2026-08-27に
> 公式サイトのリニューアルでパースが崩れた際、`round`が`match_14`のようなダミー値、
> `player_name`がクラス名になった行が生成され、**毎回新しいキーになるため既存行を上書きせず
> 153行そのまま積み上がりました**。節・ROUND・BATTLE番号をキーにすることで、同じバトルは
> 必ず同じキーになり増殖しません。また`section`が数字でない行・`result`が`WIN`/`LOSE`でない行は
> マージ時に落とすので、過去に混入したゴミ行も自動的に消えます。

`rounds.html`の「通算成績」は全選手の累計勝敗・勝率・獲得ポイントをランキング表示し、
選手名をクリックすると`?name=選手名`でその選手の試合履歴（日時・使用クラス・対戦相手・
相手クラス・勝敗・配信リンク）を一覧表示します。クラス表示にはユーザーから提供された
シャドウバースの公式クラスアイコン（`site/images/classes/`、8種のSVG）を使っています。
なおPS公式戦の戦績は`compare.html`の「表で比較」の「戦績」列からも一覧で見られます。

#### 節別詳細（battle_details.csv）

svlabo.jpは節（1節、2節、...）が終わるごとに「Premier Series 26-27 N節 試合詳細結果＆配信時間指定URL」
という記事を公開しています（例: `https://svlabo.jp/blog-entry-1793.html`）。この記事には公式サイトの
試合結果には無い情報が載っています。

- そのバトルで**実際に使ったクラス**と、**登録していたが使わなかったクラス**（BO1で何デッキ持ち込んだか）
- 配信の**該当バトル開始時点にジャンプするタイムスタンプ付きURL**

これを`data/battle_details.csv`に取り込み、`sections.html`（ナビの「節別結果」）で表示しています。使ったクラスは通常表示、登録していたが使わなかったクラスは薄く表示することで、
一目で区別できるようにしています。

**取得方法（毎日自動）**: 以前はURL（`blog-entry-XXXX.html`）に規則性が無く新記事を自動発見できない
として手動運用していましたが、カテゴリページ

    https://svlabo.jp/blog-category-61.html   （プレミアシリーズ）

がJS描画ではない素のHTMLで、記事タイトルとURLがそのまま並んでいることを確認したので自動化しました。
タイトルの命名が一貫しているため、節番号と前半/後半をタイトルから取り出せます。

```
Premier Series 26-27 7節 前半戦 試合詳細結果＆配信時間指定URL
Premier Series 26-27 6節      試合詳細結果＆配信時間指定URL   ← 1日開催の節は前半/後半が付かない
Premier Series 26-27 5節 後半戦 試合詳細結果＆配信時間指定URL
```

同じカテゴリには「試合結果＆デッキ分布」「試合結果＆デッキリスト比較」「デッキリスト変化」等の
別記事も混ざりますが、**「試合詳細結果」という語**で絞り込めます。サイドバーの「最新記事」欄にも
同じリンクが出るので記事IDで重複排除しています。既にCSVに入っている節は再取得しません。

**未実施の記事を除外する仕組み（重要）**: svlabo.jpは翌日以降の対戦分の記事を先に公開します。
その時点では対戦カード・出場選手・登録クラスは埋まっていますが、結果は空です。

```
未実施: {"pro1":"ふえた","pro2":"ミル","decks1":"567","use1":"0","use2":"0",
         "fise":"","winlose":"","URL":0}
実施済: {"pro1":"空白","pro2":"Chappy","decks1":"247","use1":"4","use2":"3",
         "fise":"先攻","winlose":"WIN","URL":1926}
```

**「配信URL (時間指定)」のリンクは未実施の記事にも出る**ので、リンクの有無では判定できません。
判定には次の2つを使っています。

1. 各バトルが実施済みか … `winlose` が `WIN`/`LOSE` で、`use1`/`use2` が `"0"` でない
2. 各ROUNDにチームバトルの行があるか … チーム戦は必ず1戦以上行われるため、決着したROUNDには
   `pro1`/`pro2` が空の行（＝チームバトル）が必ず含まれる。未実施の記事は個人戦3枠しか
   用意されておらず、この行が存在しない

1つでも未実施のバトルがある記事、またはチームバトル行が無いROUNDを含む記事は、その記事を
**丸ごとスキップ**します（中途半端な状態で取り込まないため）。試合中に巡回して前半だけ埋まった
状態を掴んでも、翌日の巡回で完全な状態を取り込み直せます。

**手動実行**: URLを直接指定して取り込むこともできます（過去分の再取得やデバッグ用）。

```
cd scripts
python scrape_svlabo_battle_details.py                       # カテゴリ巡回（自動実行と同じ）
python scrape_svlabo_battle_details.py https://svlabo.jp/blog-entry-1834.html 3
python scrape_svlabo_battle_details.py \
  https://svlabo.jp/blog-entry-1839.html 4:前半戦 \
  https://svlabo.jp/blog-entry-1851.html 4:後半戦
```

`<half>`（`前半戦`/`後半戦`）を省略すると「1記事に4ROUND入っている」前提の自動判定になります。
巡回モードではタイトルから判定するのでこの指定は不要です。

記事ページには表示用HTMLとは別に、対戦データそのものがJSオブジェクト（`battle_info`, `tour_info`）として
`<script>`タグ内に埋め込まれています。これは公式に文書化されたものではなく、ブラウザで実際に開いて調査して
見つけた構造なので、svlabo.jp側の実装が変わると取得できなくなる可能性があります（その場合は同じ要領で
再調査が必要）。重複排除のキーは`(section, half, round_no, battle_no)`なので、同じ節を複数回取り込んでも
行が増殖することはありません。

**通算成績（match_results.csv）との突き合わせについて**: `match_results.csv`（公式サイト由来、roundは
日時文字列）と`battle_details.csv`（svlabo.jp由来、section/half/round_no/battle_no採番）は採番方式が
別なので、共通のキーがありません。そのため`rounds.html`の個人成績表（`?name=選手名`）では「対戦した2チームの組み合わせ＋選手名」
（`findBattleDetail()`、`site/common.js`）で突き合わせています。取り込み済みの節に実際にその選手が
個人戦で出場していれば配信リンクと未使用クラスが表示されますが、**まだ取り込んでいない節の試合や、
その節でチームバトル枠にしか出ていない選手の試合は突き合わせが見つからず「配信: -」のままになります**
（バグではなく、単にその節のsvlabo.jp記事がまだ公開されていない/未実施として除外されているだけです。
記事が公開されて結果が埋まれば、翌日の巡回で自動的に取り込まれます）。

## 貢献度について（build_contribution.py / contribution_manual.json / scrape_uploads.py）

貢献度は、公開時（Pages のビルド）に `scripts/build_contribution.py` が毎日計算し直し、`data/contribution.json`
（公開用の出力先だけに置く）を作ります。計算式は元の配点シミュレーターの案Aと同じです。配点も案Aと同じですが、投稿動画は4点から2点に下げ（2026-11-17）、ショート動画を別の項目（1点）に分けています（2026-11-18）。
2026-11-17 までは第10節終了時点の値を `site/contribution.js` に直接書いていました。

| 項目 | 元データ | 更新 |
|---|---|---|
| 競技 | `match_results.csv` の個人戦（バトル1〜3）の勝敗 | 自動 |
| 配信（ライブ合計・1本あたり） | `streams.json` の 8月3日〜最新のライブ配信 | 自動 |
| 配信（投稿動画） | `uploads.json`（`scrape_uploads.py`。レギュラーシーズン開始日以降の、ライブ配信・プレミア公開・ショート以外の動画）の合計再生数。配点2 | 自動。`uploads.json` が無い間は shadowverse-reference.com の11月4日の値 |
| 配信（ショート） | `uploads.json` のショート動画（180秒以下で縦長）の合計再生数。満点の基準もショートだけの最高値。配点1（`weights` の `VS`） | 自動 |
| ランクマッチ補正 | `svlabo_leaderboards.csv` の第8弾前半戦以降・各クラス100位以内の回数。満点の基準は最多回数の選手。`players` に `"ladder_weight": 3` がある選手は回数を3倍で数える（智念せいら、2026-12-17〜） | 自動（新しい期間も自動で入る） |
| 表彰・大会加点・note・WGP予選 | `data/contribution_manual.json` | 手入力 |
| 世界大会（Shadowverse World Grand Prix 2026） | `players[].wgp` の結果。優勝7点を上限に、WGP予選と同じ比率（優勝7・準優勝5.6・3位4.2・ベスト8 3.5・Day 1 出場2.8。`weights` の G1・G2・G4・G8・GD）。大会加点とは別の枠 | 手入力（2026-12-17〜） |
| Twitchのみの選手（Chappy）の配信 | `twitch_streams.json` の配信ごとの平均同接と配信時間を `twitch_conversion.json` の式で再生数に換算し、YouTube の選手と同じ「ライブ合計」「1本あたり（中央値）」で採点（`send` が `twitch`）。2026-11-29 までは11月4日の視聴時間からの推計（`send` が `twitch_est`） | 取り込み時（2026-11-30〜） |
| チーム活動（配点5）・チーム横断（配点3） | `team_activity.py` が集めた2026-06-22以降の参加件数を、最多の選手を満点にして対数で比べる（`5 × log(1＋件数) ÷ log(1＋最多件数)`）。チームごとの件数と点数も同じ式で出す。詳細は「チーム活動について」 | 自動（2026-12-08〜）。外部大会のコーチなどは手入力 |
| Bilibiliが主な配信先の選手（Mishadow51）の配信 | 投稿動画は YouTube と `bilibili_videos.json`（本人の投稿一覧に出る動画。共同クレジットの動画を含み、ライブ配信の録画は除く）の合計再生数。2026-12-17 からは `vision_channels.json`（Shadowverse Vision の集計）の方が新しければそちらを使う。ライブ合計・1本あたりの2項目は、PS・note・表彰・投稿動画・ショートの合計から換算（`send` が `bilibili`） | 自動（2026-11-29〜） |

満点の基準（競技の最高素点、ライブ再生数・1本あたり・投稿動画の最高値）も毎回計算し直すので、
他の選手の数字が伸びると、自分の点数が下がることがあります。

### 個人とチームの補正（2026-12-08〜）

- 個人の貢献度 = PS・配信・note・表彰の合計（小数第1位で丸め）＋ 大会加点 ＋ WGP予選 ＋ 世界大会 ＋ ランクマッチ補正 ＋ チーム活動 ＋ チーム横断 ＋ 手入力の補正
- チームの貢献度 = 所属選手の個人の貢献度の平均 ＋ チームの補正（チーム活動・チーム横断の点〔チームごとの件数で計算〕＋ 手入力のチームの補正）。
  貢献度ページの「チーム別の貢献度」のグラフと「チームの補正」の表はこの値。選手個人のチーム活動の点は平均の中に入っており、
  チームの補正とは別に数える
- 手入力の補正は、個人は `players` の該当選手に `"adjustments": [{"label": "名前", "points": 1.5, "note": "理由", "url": "出典"}]`、
  チームは `"team_adjustments": {"RC": [{"label": "名前", "points": -1, "note": "理由", "url": "出典"}]}`（キーは players.csv の team_tag）。
  マイナスも書ける。グラフではマイナス分を棒の右端に薄く塗って破線で囲み、濃い部分の長さが合計点になる

### 手入力分の追加（`data/contribution_manual.json`）

`players` の該当選手に追記します。
- 表彰: `awards` に `{"name": "ベストバウト賞", "event": "第3回アワード（第12節の試合）", "kind": "B"}`。`kind` は P（プロモーションスター賞）か B（ベストバウト賞）
- 大会: `tournaments` に `{"event": "大会名（日付）", "result": "準優勝", "kind": "second", "url": "結果の出典URL"}`。`kind` は win / second / third / top8
- note: `note` の `score`（0〜3の評価値）と `articles`
- 世界大会: `wgp` に `{"result": "top4", "detail": "準決勝で〇〇に0-3（3位）"}`。`result` は win / second / top4 / top8 / day1
- 配点を変えるときは `weights`。選手名の svlabo 上の別表記は `svlabo_name_aliases`（`site/common.js` の `NAME_ALIASES` と合わせる）
- 第10弾など新しいカードパックの期間名は `expansion_labels` に足すと「第10弾 前半戦」の表記になる（足さなくても svlabo の期間名で表示される）

## チーム戦績について（team.html）

チーム単位で「第1節 3-1 勝ち」「第2節 4-0 勝ち」のような行を14節分並べ、行をクリックするとそのROUNDの
バトル内訳が開くページです（アコーディオン。開閉は順位表と同じく`<details>`）。上部のチップでチームを切り替え、
`?team=CR`で直接開けます。指定が無ければ現在1位のチームを表示します。順位表でチームを開いたパネルにも
このページへのリンクがあります。

| 部分 | データ元 |
|---|---|
| 順位・ROUND勝敗・W/L DIFF・BATTLE POINT | 順位表と同じ`computeTeamStandings()` |
| 各行（日付・対戦相手・スコア） | `schedule.csv`。未実施の節も時刻付きで薄く表示する |
| 行を開いた中身 | `battle_details.csv`（チームバトル・使用/未使用クラス・先攻後攻・配信リンク付き） |
| 同上（battle_details.csvに無い節） | `match_results.csv`で代替。個人戦3枠だけで、チームバトル・クラス候補・配信は無い |
| 選手別・使用クラス別・先攻/後攻 | 行を開いた中身と同じバトル一覧から集計 |

`battle_details.csv`の`fise`と`winlose`はteam1側から見た値なので、team2側のチームを表示するときは反転しています。
`match_results.csv`の`half`は「前半/後半」、`schedule.csv`は「前半戦/後半戦」と表記が違うため、突き合わせ時に揃えています。

3節・6節（1日4ROUND開催の節）は`battle_details.csv`にデータが無く、チームバトルが取れていません。そのため選手別の
「チームバトル」行と先攻/後攻はその節を含まず、ページ下部に何ROUND分が対象外かを表示しています。
スコアそのもの（schedule.csv）は全節そろっており、全8チームで`result.json`の勝敗・DIFF・BATTLE POINTと一致することを確認済みです。

`sections.html`（節別結果）との違いは軸だけです。あちらは「ある節の全ROUND」、こちらは「あるチームの全節」を見ます。

### チームバトルの担当（2026-12-22〜）

チームバトル（BATTLE4・5）は、個人戦で使わなかったクラスから選びます。各クラスは個人戦の選手のだれか1人が持ち込んだもの
（`battle_details.csv`の`class1_pool`・`class2_pool`）なので、**チームバトルで使ったクラスを持ち込んだ選手を「担当」**とします。
Shadowverse Vision の「チーム戦(バトル4・5)をピックしたデッキの担当選手」と同じ考え方で、新しい取得は要りません。
2026-12-22 時点の全122件（第1〜11節、両チーム分）で担当が1人に決まること、ふえたの個人戦の成績（7勝4敗）と
持ち込みクラスの回数（ネメシス×8 など）が Shadowverse Vision と一致することを確かめています。
集計は`site/team-stats.js`（`tsRoundBattles()`の`owner`・`oppOwner`、`tsAggregate()`の`byOwner`・`teamBattles`）。
チーム戦績では、行を開いたチームバトルの下に「担当 だれ」、ページ下部に「チームバトルの担当別」と「チームバトルの担当デッキ」を出します。

### チーム成績の画像（team-summary.html・team-card.html、2026-12-22〜）

2種類あります。チーム戦績の「成績を画像で見る」から入るのは**まとめ版**（`team-summary.html`、`drawTeamSummary()`）で、
詳細版にあるチームバトルの担当デッキの一覧と担当の列を外し、チームバトルは選手別の一番下に1行（成績と使ったクラス）でまとめています
（利用者の希望「情報が多すぎる」「チームバトルの詳細は非表示」）。**詳細版**（`team-card.html`、`drawTeamCard()`）は残してあり、
2つのページは互いにリンクしています。順位表の画像はどちらも同じです。まとめ版のファイル名は `SVPS_summary_4_LVH_s11.png`・`SVPS_summary_s11.zip`。
`style.css` の `canvas { max-height: 420px; }`（グラフ用）が効くと画像が縦につぶれるので、`.team-card-canvas` で `max-height: none` にしています。

以下は詳細版の説明です。

順位表と8チーム分の成績を、白地に深緑（`#00463c`）の画像にします（横1200px相当、2倍の解像度で書き出し）。
チームの画像は、順位・ROUND勝敗・DIFF・BATTLE POINT、節ごとの結果（14節）、選手別（個人戦の成績と勝率、チームバトル担当の成績、
使用クラス）、クラス別、先攻・後攻、チームバトル全体、チームバトルの担当デッキの一覧です。数字はチーム戦績と同じ`team-stats.js`の集計です。
「第N節終了時点」は、その節までの全試合が終わっている一番大きい節です。
保存するファイル名は英数字だけ（`SVPS_team_4_LVH_s11.png`、`SVPS_teams_s11.zip`）。日本語の名前は、ブラウザによっては保存時に「download」になるためです。
ZIP はページの中で作っています（無圧縮。PNG はもともと圧縮済み）。フォントは Google Fonts の Noto Sans JP と Inter Tight を、このページだけ読み込みます。

## 選手一覧について（players.html）

選手個別ページ（`player.html`）への入口です。

もともとトップページ（`index.html`）がこの役割を兼ねていましたが、あちらはチーム順位表が主役で、
選手カードはアコーディオンの中に畳まれており**既定で開いているのは1チームだけ**でした。
「選手一覧」という名前なのに37人中4〜5人しか見えておらず、個別ページへ辿り着きにくい状態だったため、
**順位表（`index.html`）と選手一覧（`players.html`）に役割を分けました**。

絞り込みは**チームが主、名前検索が従**です。実際の使い方として「CRの選手を見たい」の方が
「名前を打ち込んで探す」より多いためです。検索欄は選手名だけでなくチーム名・チームタグにも
一致するので、「レバンガ」でも「zeta」でも絞り込めます。

選手カードは順位表と同じ`.player-card`をそのまま使っており、見た目の作りは変えていません。
全員表示のときだけチームごとに見出しで区切り、絞り込み中・検索中は見出しを挟まず単純に並べます。

`?team=CR` `?q=名前` のクエリを付けて、絞った状態のURLを直接開くこともできます。

## 比較の表について（compare.html の「表で比較」）

全選手を13列のソート可能な一覧表にまとめたページです。旧`ranking.html`（1指標ずつ順位を出す）は
このページと役割が完全に重複していたため廃止し、あちらにしか無かった機能をこちらに移しました。

| 列 | 内容 |
|---|---|
| チーム / 名前 | 名前から選手詳細へ飛べる |
| フォロワー | Xフォロワーの現在値 |
| フォロワー30日 | 30日前との増減（実数と率） |
| 登録者 | YouTube登録者の現在値 |
| 登録者30日 | 30日前との増減（実数と率） |
| 戦績 | PS公式戦の通算勝敗 |
| 配信回数 / 配信時間 / 平均再生数 / 1時間あたり再生数 | YouTube のライブアーカイブと、取り込んだ Twitch・Bilibili の配信の選手ごとの集計（`stream_stats.json`。Twitch の再生数は換算値で※付き）。期間セレクタで直近30日（既定）・直近90日・2026年6月〜・全期間を切り替え（全期間は選手ごとに取得開始日が違う） |
| 最高順位 / BEYOND回数 | svlabo.jpのランクマッチデータ由来 |

**なぜ「直近」の列を足したか**: 現在値だけだと、もともと母数の大きい選手が常に上位に来るだけで
「最近伸びているか」が分かりません。通算配信時間も同様に「昔たくさん配信した人」が有利になります。
そこで直近の増減・活動量を別列として持たせています。

**増減は実数と率の両方を出しています**。実数だけだと母数の大きい選手が常に上位になり、
率だけだと母数の小さい選手が跳ねるためです（実際、増加数トップともっちゃま、伸び率トップの
つきあかめんは別人です）。緑が増加、赤が減少です。

**30日比の仕組み**: `history.csv`は`followers`/`youtube_subscribers`を毎日`current`として
記録しているので、最新の観測日から30日前に最も近い観測を探して差を取ります（`changeOverDays()`）。
取得が落ちた日があってもいいように前後3日まで許容し、それでも見つからなければ「-」にします。
現時点では37人全員でフォロワーの30日比が出ています（登録者はYouTubeチャンネルが無いChappyのみ「-」）。
なお`history.csv`は2026-07-26開始なので、30日比が出せるのは2026-08-25以降です。

**配信の列**: 以前は shadowverse-reference.com 由来の「直近1ヶ月の配信」「配信時間」「動画本数」でしたが、
取得元が2026年10月中旬に更新を止めたため、2026-11-04 に YouTube の配信データ（`streams.json`）からの集計に
置き換えました。「1時間あたり再生数」は、再生数の合計を配信時間の合計で割った値で、長時間配信が多い選手と
短い選手を公平に比べるための列です。集計日は表の上に出ています。

## 日程について（schedule.csv / トップページの「次の節」）

公式サイトのSCHEDULE & RESULTSページには、レギュラーシーズン14節分の日程が最初から全部
載っています（対戦カードも確定済み）。これを`scrape_schedule.py`が毎日取得して
`data/schedule.csv`に保存します。一度CSVに入れた日程は、公式の構成が変わっても残ります。

`schedule.csv`のスキーマ:

| 列 | 内容 |
|---|---|
| section | 節番号（1〜14） |
| half | `前半戦` / `後半戦` / 空（第3節・第6節のように1日で4ROUND開催する節は空） |
| date | 開催日（YYYY-MM-DD） |
| weekday | 曜日（SAT/SUN/WEDなど公式表記のまま） |
| time | 開始時刻（HH:MM）。**未発表なら空** |
| round_no | その日の中でのROUND番号 |
| team1 / team2 | 対戦する2チームのteam_tag |
| score1 / score2 | バトル勝ち数。未消化なら空 |

**開催時刻は消化済みの節にしか入っていません**（公式が直前に発表する運用）。日付と曜日は
14節分すべて入っています。時刻が空の行は「日付は決まっているが時刻未定」を意味します。

### なぜカレンダーにしなかったか

当初カレンダー形式を検討しましたが、日程の実データを見てやめました。シーズンは
2026/07/11〜2027/01/24の約7ヶ月ですが、**開催日は23日しかありません**。

| 月 | 開催日数 |
|---|---|
| 2026-07 | 4 |
| 2026-08 | 6 |
| 2026-09 | 3 |
| 2026-10 | 3 |
| 2026-11 | 3 |
| 2026-12 | 1 |
| 2027-01 | 3 |

月グリッドにすると30マス中3マス程度しか埋まらず、12月は1日だけです。月送りを7回押しながら
ほぼ空白のマスを眺めることになり、スマホでは7列グリッドの負担も大きい。そのため
「次の節だけを大きく出す」形にしました（`index.html`の`nextSectionHTML()`）。

### 「次の節」の定義

**まだ消化していない試合が残っている、一番小さい節**です（`common.js`の`findNextSection()`）。
節の中で前半戦だけ終わって後半戦が未消化、という状態があるため「次の開催日」ではなく
「節単位でまだ終わっていないもの」を採っています。その節の中で既に終わった日は
薄く表示して「終了」と付け、未消化の日を主役として出します。全節消化済みなら
「全日程終了」と表示します。

## スマホのナビについて

ナビが6項目（現在は7項目）になり、スマホでは横一列に収まりません。以前は横スクロールにしていましたが、
スクロールできることが気付かれにくく現在地も分かりにくいため、**画面幅768px以下だけ
折りたたみメニュー（ハンバーガー）**に変えました。

チェックボックスとlabelで作っているのでJavaScriptは不要です。769px以上ではチェックボックスと
labelを`display:none`にするだけで従来のタブ表示に戻るため、**PC表示は一切変わりません**。

> `<details>`/`<summary>`でも作れますが、その場合PCでもナビ本体が折りたたまれてしまい、
> UAスタイルを上書きする必要が出るため採用しませんでした。

## 公式サイトのリニューアルについて（2026-08-27）

`ps.shadowverse-wb.com` が全面リニューアル（Svelte製に作り直し）され、DOMもテキストの並びも
全部変わりました。旧クラス名（`.results__game` / `.results__team-name` / `.results__score-num` など）は
1件もヒットしなくなり、これに依存していた3つのスクリプトが同時に壊れました。

| スクリプト | 壊れ方 | 対応 |
|---|---|---|
| `scrape_ps_results.py` | モーダルの並び順決め打ちが崩れ、列が1つずつズレた行を153行書き込んだ | DOM構造ベースに全面書き換え＋検算追加 |
| `scrape_result.py` | セレクタが全滅。ただし検算が効いて既存result.jsonは保護された（取得は停止） | 新セレクタに更新 |
| `scrape_player_images.py` | 画像のホスト・パスが変わり、ページもSPA化してrequestsでは読めなくなった | Playwright描画＋新URL規則に更新 |

新しいDOMではクラス名に `svelte-xxxxx` というハッシュが付きます。**これはビルドのたびに
変わるのでセレクタに使ってはいけません**。各スクリプトはハッシュを含まない部分
（`battle-card`, `-score-value`, `-team-score-name` など）だけを使っています。

このリニューアルで公式サイト側にも「残り登録デッキ」とデッキリストURLが載るようになりました
（svlabo.jpから手動で取り込んでいる`battle_details.csv`と同種の情報）。現時点では取り込んでいません。

## 既知の制約・注意点

- **shadowverse-reference.comは非公式のファンサイトです**（ps.shadowverse-wb.comは公式サイト）。
  仕様変更やサイト停止のリスクは常にあります。各スクリプトは失敗しても他のスクリプトの実行を
  妨げないように `continue-on-error: true` にしていますが、パースが崩れた場合は
  `data/snapshots/*_debug*.json` や `*_raw*.json` を見て正規表現/パーサーを調整してください。
  （各スクリプトは失敗時もこのデバッグ用の生テキストを必ず保存し、ログにも直接出力するようにしています）
- **Xフォロワー数（scrape_x.py）**: 2026-10-27までは shadowverse-reference.com から取っていましたが、
  あちらは週1回（水曜）しか更新されず、2026-10-08 を最後に更新が止まったため、FxTwitter API
  （`https://api.fxtwitter.com/2/profile/{x_handle}` の `user.followers`）に切り替えました。
  無料・認証不要で、毎日実数が取れます。X公式APIは新規の無料枠が無く従量課金のみ、x.com の直接
  スクレイピングはログイン必須の範囲が多くサーバーからはブロックされやすいため採用していません。
  FxTwitter は非公式サービスなので、使えなくなった場合は別の手段を探す必要があります。
  まれに一時的な 404 が返るため1人3回まで再試行し、それでも取れない選手はその日の行を書きません。
  10/9〜10/27 は取得元が止まっていたため、10/8 と同じ値が入っています（さかのぼって取り直す手段はありません）。
- **shadowverse-reference.com**: 配信時間・視聴時間・再生回数・動画本数は隔週の期間集計を過去分までさかのぼって
  取得できます。なお実データ確認の結果、各行の順位・選手名の後ろに単独のタブ文字だけの行が
  挟まっていたため、パース前にタブ文字を除去する処理を入れています。
- **ps.shadowverse-wb.com（PS戦績）**: 「試合結果詳細」モーダルは実際にGitHub Actions上で
  取得した生テキストを元に、「BATTLE Nトークンの前後を選手名/クラス/勝敗/獲得ポイントとして
  読み取る」ロジックに書き換え済みです（`parse_battles()`）。「チームバトル」という
  個人に紐づかない対戦枠は成績から除外しています。対戦相手の名前・使用クラスも
  同じトークン列から取得し、`match_results.csv`に記録しています（詳細は
  「試合結果について」参照）。
- **YouTube登録者数（scrape_youtube.py）**: メインはYouTube Data API（`channels.list`）による
  取得です。**ただし API が返す登録者数も上3桁に丸められています**（2026-10-29 にキーを設定した後も、
  ぱらちゃんは 45,600 のまま。YouTube 側の仕様で、1,000人を超えるチャンネルは上3桁に丸めた値しか公開されない）。
  当初は「キーを設定すれば端数まで取れる」と考えていましたが、これは誤りでした。APIキーの
  取得方法は上記「YouTube Data APIキーの取得方法」を参照してください。
  キーが未設定の場合、またはAPI呼び出し自体が失敗した場合（キー無効・クォータ超過など）は、
  自動的にチャンネルページ（/about）のHTMLをスクレイピングする旧方式にフォールバックします。
  37チャンネル全部を実際に確認したところ、この旧方式では登録者数が概ね1万人を超えるチャンネル
  （12チャンネル）はYouTube側の表示自体が「1.35万人」のように丸められてしまい、端数まで
  取得できません（これがそもそもAPI方式に切り替えた理由です）。端数まで必要なチャンネルが
  含まれる場合は、APIキーの設定を推奨します。
  Chappyのみ、shadowverse-reference.com上でもYouTubeチャンネルが確認できず（Twitchのみで
  配信）、両方式とも対象外になります。
  このサイト自体には登録者数の推移データはなく「現在値」しか取れないため、Xフォロワー数と同様、
  このスクリプトを動かし始めた日からhistory.csvに蓄積されていきます。
- **Twitchのフォロワー数は今のところ自動取得していません**: 37名中8名
  （ねぎま、glory、Toby、もっちゃま、ぱらちゃん、折り紙、Chappy、Stylish_deko）は
  Twitchでも配信しており、players.csvにtwitch_url列として保持していますが、フォロワー数の
  自動取得はまだ実装していません。理由は2つあります。
  1. Twitchの公式Helix APIでフォロワー数を取得する`Get Channel Followers`エンドポイントは、
     配信者本人（またはそのモデレーター）のOAuthトークンでのアクセスしか許可されておらず、
     アプリ側の資格情報だけでは他人のチャンネルのフォロワー数を取得できない仕様になっている
     （2023年のAPI変更以降）。
  2. 非公式のGraphQL API（`gql.twitch.tv`）経由で取得する方法も試したが、フォロワー数を含む
     クエリの正しいpersisted queryハッシュ値を特定できなかった（Twitchの公式Webクライアントの
     内部実装に依存しており、頻繁に変わる可能性が高く、svlabo.jpよりもさらに壊れやすい）。
  もしTwitchのフォロワー数も追跡したい場合は、8名それぞれに自分のチャンネルでこのツール用の
  アプリを認可してもらう（現実的に厳しい）か、GraphQLの正しいクエリを別途調査する必要がある。
- **開発環境での制約**: このリポジトリのコードは、Claudeの実行サンドボックス環境ではネットワーク制限により
  Playwrightのブラウザバイナリをダウンロードできず、実際にブラウザを起動しての動作確認はできません。
  そのため、GitHub Actions上で実際に取得された生ログ（タイムスタンプ付きログファイル）を
  ダウンロードして送ってもらい、そのテキストに対してパース処理を書いて検証する、というやり方で
  デバッグしています。今後もエラーが出た場合は、Actionsの実行結果ページ右上の「...」から
  「Download log archive」でログ一式をダウンロードし、このチャットに添付してもらえれば
  同じ方法で調査できます。

## チーム順位について（result.json）

トップページ（`index.html`）はチームを現在の順位順にアコーディオン表示しますが、その順位の元データが
`data/result.json`です。もともとは別プロジェクト（予想サイト「2026ps-fixed」）で使われていた
スキーマをそのまま踏襲しています。

```json
{
  "status": "in_progress",
  "teams": [
    { "id": 1, "win": 1, "lose": 0, "diff": 2, "battlepoint": 3 },
    ...
  ]
}
```

`id`とチームの対応（`teams.json`由来、固定）:

| id | team_tag | チーム名 |
|---|---|---|
| 1 | CR | Crazy Raccoon |
| 2 | ZETA | ZETA DIVISION |
| 3 | DFM | DetonatioN FocusMe |
| 4 | VRL | VARREL |
| 5 | MRG | MURASH GAMING |
| 6 | RC | REJECT |
| 7 | RDL | RIDDLE ORDER |
| 8 | LVH | レバンガ北海道 |

各項目の意味（1ROUND＝チーム対チームの1試合。複数バトルで構成され、先に3バトル取った側が勝ち）:

- `win` / `lose`: ROUND単位の勝敗数
- `diff`: バトル単位の得失差。全ROUNDの「自分のバトル勝ち数 − 相手のバトル勝ち数」の合計
  （例: 3-1で勝ったら+2、1-3で負けたら-2）。8チーム合計は必ず0になります
- `battlepoint`: バトル単位の勝ち数の累計（負けた分は引かない。例: 3-1で勝ったら3、1-3で負けたら1）。
  この値の大小で順位を決め、同点なら`diff`で並べます

**このファイルは`scrape_result.py`が毎日自動生成します。**
取得元は公式サイト`https://ps.shadowverse-wb.com/26-27/schedule-results/`です。
各ROUNDのスコア（例「Crazy Raccoon 3 - 1 ZETA DIVISION」）だけを読み取り、上記4項目はすべて
こちら側で計算しています。この計算方法は第1〜4節の全16ROUNDで公式順位表と突き合わせ、
8チーム全項目が一致することを確認済みです。

> 以前は別プロジェクトの予想サイト（uthomeless-public-tool）が公開しているJSONをそのまま
> コピーしていましたが、公式が結果を出してもあちら側を手で更新するまで順位が古いままになる
> という問題があったため、公式から直接計算する方式に変更しました。外部ツールへの依存はありません。

取得や検算に失敗した場合は、既存の`data/result.json`を一切書き換えずに終了します。検算の内容は
「実施済みの試合が1件以上読めているか」「得失差の合計が0か」「勝敗数の合計が試合数と一致するか」
「players.csvに無いチーム名が出てきていないか」の4点です。1つでも落ちればスクリプトは異常終了し、
既存ファイルはそのまま残ります（ワークフロー側は`continue-on-error: true`なので他の処理は続きます）。

`status`と`confirmed_odds`は手動で設定しうる項目なので、既存ファイルの値をそのまま引き継ぎます。

値を一時的に手で直したい場合は`data/result.json`を直接編集してpushすることもできますが、
次回実行時に公式サイトの値で再計算・上書きされます。恒久的に手動運用したい場合はワークフローから
該当ステップを外してください。

まだ一度もデータがない（8チーム全員 win=lose=0）場合は、`site/common.js`の
`computeTeamStandings()`が自動的に`data/match_results.csv`（選手個人の試合結果の集計）から
順位を計算するフォールバックに切り替わります。ただしこちらは個人戦の合計ポイントだけを見ており、
公式の得失差ボーナスなどは反映されないため、正式な順位としてはresult.jsonの自動取得を優先します。

## ページの読み込みの軽量化について（build_site_data.py）

2026-11-04 まで、全ページが `data/history.csv`（約8.7MB）を毎回読み込んでいました。中身の大半は、
更新が止まった shadowverse-reference.com の期間集計を毎日記録し直した行で、画面ではもう使っていません。
選手詳細の配信分析も、全選手分の `streams.json`（約1.8MB）を読んでから1人分に絞っていました。

そこで、GitHub Pages のビルド時（`daily-update.yml` と `deploy-pages.yml` の「Build Pages output」）に
`python3 scripts/build_site_data.py _site/data` を実行し、ページが読む小さなファイルを作るようにしました。
これらは公開用の出力先にだけ置き、リポジトリには入れません（毎日の差分を増やさないため）。

| ファイル | 中身 | 使うページ |
|---|---|---|
| `timeseries.json` | 選手ごとの Xフォロワー数・YouTube登録者数の日次推移（約150KB） | 全ページ（`common.js` の `loadData()`） |
| `stream_stats.json` | 選手ごとの配信集計（直近30日・直近90日・2026年6月〜・全期間） | 比較 |
| `streams/{チャンネルID}.json` | 選手1人分の配信一覧 | 選手詳細の配信分析 |
| `stream_ranking.json` | 2026年6月以降の全配信（約600KB。月・チームごとの集計はページ側） | 配信ランキング |
| `video_ranking.json` | レギュラーシーズン中の投稿動画（YouTube の `uploads.json` と Bilibili の投稿動画。ショートは `is_short`）。貢献度の「投稿動画」「ショート」と同じ範囲 | 配信ランキングの「投稿動画ランキング」 |

これで1ページあたりの読み込みは、約9MBから150〜250KB程度になりました。比較と BEYOND は、ランクマッチの
CSV（約0.6MB）を読むため1.3MB程度です。`build_site_data.py` は標準ライブラリだけで動きます。

`timeseries.json` や `streams/*.json` が無いとき（`site/` を手元で直接開いた場合など）は、ページ側が
`history.csv` / `streams.json` を読む形に自動で戻ります。`loadData()` が返す `history` の行の形は、
history.csv と同じ `{date, player_name, metric, period, value}` です。

## 空・読み込み中・エラーの表示について

全ページで、`common.js` の `stateHTML(kind, title, detail)` を使って表示を揃えています。
`kind` は `"loading"`（読み込み中、回転する印つき）、`"empty"`（データが無い・該当なし。点線の枠）、
`"error"`（読み込み失敗。赤い枠）の3種類です。ページ全体のデータ読み込みに失敗したときは
`loadErrorHTML(err)` で「データを読み込めませんでした」と再読み込みの案内を出します。
以前の `empty-note` / `error-banner` は使っていません（CSS は残してある）。

## 配信分析について（scrape_streams.py / data/streams.json / stream-analysis.js）

選手詳細ページの下部に、YouTube のライブ配信の分析を出しています。期間（直近30日・直近90日・2026年6月〜・全期間）を
選べ、初期表示は2026年6月〜です。全期間の表示名には、その選手の取得できている最古の配信の年月を付けています
（全期間（2025年6月〜）の形）。次の内容を表示します。

- 配信回数（週あたり）、配信した日数、合計・平均配信時間、平均再生数、最多再生
- 配信ごとの再生数（棒）と配信時間（折れ線）。横軸は日付で、配信の無い日も空けて並べる（2026-12-12〜。それまでは配信1本ごとに
  等間隔で並べていた）。同じ日の配信は棒を積み上げる。期間が400日を超えるときは月曜始まりの1週間ずつにまとめる
- 配信ごとの平均同接（2026-12-12〜）。横軸は上のグラフと同じで、左右の目盛りの幅を固定して位置をそろえている。
  YouTube は配信中に記録した同接（`data/live_sessions`。`build_site_data.py` が動画IDで突き合わせ、`streams/{id}.json` に
  `live_avg`（平均同接）・`live_peak`（最大同接）・`live_cov`（記録率）を付ける）、Twitch は TwitchTracker の平均同接。
  同じ日に複数の配信があれば、配信時間で重み付けした平均を出す
- 週ごとの配信時間
- 配信している曜日×時間帯（日本時間）のヒートマップ。1本の配信を開始から終了まで1時間刻みでたどり、
  重なった時間帯をそれぞれ1回と数える（日をまたぐ配信は翌日の曜日側にも入る）
- タイトルの傾向（クラス名や「ランクマッチ」「ミラー」「雑談」などのキーワードごとの回数と平均再生数）
- 配信一覧（日時・配信時間・再生数で並べ替え可、YouTube へのリンク付き）

**取得方法**: `scrape_streams.py` が毎日、各チャンネルの「ライブ」タブ（`/channel/{id}/streams`）に
埋め込まれた ytInitialData から直近30本の動画IDとタイトルを読みます（初回だけは続き（continuation）を
たどり、1年前より新しい配信までさかのぼる。2026-10-29 の初回で36チャンネル・のべ4,559本）。
各配信の正確な開始・終了時刻、配信時間、再生数は **YouTube Data API の `videos.list`**（50本で1ユニット）で
取ります。GitHub Secrets の `YOUTUBE_API_KEY` が必要です（取得方法は「YouTube Data APIキーの取得方法」）。
開始から14日以内の配信は再生数を毎日取り直します。

当初はAPIキーなしで、視聴ページ（`/watch?v=`）の ytInitialPlayerResponse から読む作りにしていましたが、
GitHub Actions のサーバーからだと YouTube にボットと判定されて `LOGIN_REQUIRED` が返り、1本も取れませんでした
（2026-10-29。手元の PC のブラウザからは取れる）。視聴ページ方式はキーが無いとき用に残してありますが、
Actions では10回続けて失敗した時点でその日の取得を打ち切ります。

**対象外**: メンバー限定・非公開の配信（`status: "unavailable"`）。Twitch・Bilibili の配信は 2026-11-30 から
`other_streams.py` で入れている（「Twitch・Bilibili の配信の取り込みについて」）。Chappy は Twitch の配信で配信分析が出る。

**壊れたとき**: YouTube の画面の作り（JSONの構造）が変わると取れなくなります。その場合も既存の
`streams.json` は消さず、取れたチャンネル・配信だけを更新します。視聴ページが10回続けて失敗した日
（ボット判定などを疑う）は、その日の取得を打ち切ります。

**クォータ**: 無料枠は1日10,000ユニット。初回（4,559本の詳細）で約100ユニット、以降は新しい配信と
直近14日分の取り直しで1日数ユニットです。キーが無効・クォータ超過のときは、取れたところまで反映して
残りは翌日に回します。ライブタブが読めなくなった場合（YouTube の画面変更）は新しい配信が見つからなくなるので、
その時は API の `playlistItems.list`（アップロード一覧）で配信を探す形に切り替えるのが次の手です。

**タイトルの傾向の注意**: 多くの配信タイトルに定型で入る「Shadowverse: Worlds Beyond」は、キーワード判定の
前に取り除いています（残すと全配信が「BEYOND」に数えられるため）。

## 選手写真について（scrape_player_images.py）

各選手のページ（`https://ps.shadowverse-wb.com/26-27/teams/{ps_slug}`）に掲載されている
プロフィール写真を取得し、`site/images/players/` にキャッシュして選手一覧・選手詳細ページに
表示しています。`ps_slug`は players.csv に列として持たせています（例: Atomなら`atom`）。

- 写真は基本的にシーズン中頻繁には変わらない想定のため、一度取得した選手はスキップし、
  再ダウンロードしません。差し替えたい場合は該当ファイルを`site/images/players/`から
  手動で削除してから`scrape_player_images.py`を再実行してください。
- 写真がまだ無い選手（初回push直後や、取得に失敗した選手）は、チームカラーの円に
  頭文字を表示するフォールバック表示になります（`site/common.js`の`avatarHTML()`）。
- **出典・権利について**: これらの写真は公式サイト（ps.shadowverse-wb.com、Cygames運営）に
  掲載されている選手プロフィール写真で、著作権は運営元に帰属します。本スクリプトは
  非商用の個人的なファントラッカー用途としてキャッシュ・表示するものです。公開する
  リポジトリ/サイトの性質によっては、権利者の意向を確認したり、キャッシュせず外部URLに
  直接リンクする形（写真を自分のリポジトリに置かない）に変更したりすることも検討してください。

## 配信中の同接の記録について（poll_live.py / live-poll.yml）

過去の配信の同接（同時接続数）は、YouTube・Twitch・Bilibili のどれも公式には提供していません。
ライブ配信の再生数が無い Twitch（Chappy と同時配信の7名）と Bilibili（Mishadow51）を YouTube と同じ基準で
比べるため、2026-11-29 から配信中の同接を自分たちで記録しています。

- 取得元は Shadowverse Vision（非公式ファンサイト、https://shadowverse-vision.com/ ）の配信状況API
  `https://shadowverse-vision.com/api/live`（2026-12-09〜）。PS選手全員の YouTube・Twitch・Bilibili と、
  チームのアナリストの配信が1回の読み取りで取れる。robots.txt は全ページ許可。`playerId` は `players.csv` の `ps_slug` と同じ。
  アナリストは `playerId` が `staff:チーム/名前` で、記録では `staff` が true になる
- Shadowverse Vision 側で値が最大8分ほどキャッシュされるため、`updatedAt` が新しくなった回だけ記録する
- `live-poll.yml` は1回の実行で約5時間45分、2分おきに読み、終わる直前に次の実行を自分で起動する。
  毎時41分の定期実行は、GitHub 側で間引かれて1日2〜3回しか動かないことがあるため、連鎖が切れたときの再開用
- 2026-11-29〜12-08 は YouTube Data API・Twitch Helix API・Bilibili の公開APIを直接読んでいた。Twitch のキーが無く、
  YouTube は新しい配信の発見が遅れて記録率（`coverage`）が0.1〜0.5と低かったため切り替えた
- 結果はコミットせず actions/cache に置き、`daily-update.yml` が1日1回 `merge_live_sessions.py` で
  `data/live_sessions/YYYY-MM.json`（配信開始日の月ごと）に取り込んでコミットする
- 1配信1行。`avg_viewers`（時間加重平均）、`peak_viewers`、`viewer_hours`（平均同接 × 配信時間）、
  `coverage`（記録できた時間 ÷ 配信時間）、`samples`（開始からの秒と同接の組）
- 記録の間が20分（`GAP_LIMIT`）を超えたところは空白とみなし、平均と記録率に入れない。Shadowverse Vision の更新は約15分15秒おき
  （2026-12-09 の実測）。12-12 までは15分にしていたため記録の間がほぼ全部空白扱いになり、記録率が0.13前後と低く出ていた。
  `merge_live_sessions.py` が取り込むたびに Shadowverse Vision の分を今の式で計算し直すので、それまでの分も直る
- 配信の終了時刻は、最後に配信中だった `updatedAt`（実際の終了は最大10分ほど後）
- `key` は `yt:動画ID`、`tw:ログイン名:開始UNIX秒`、`bb:ルーム番号:開始UNIX秒`。同じキーが既にある場合は記録率の高い方を残す
- 選手詳細の配信分析の「配信ごとの平均同接」に使っている（2026-12-12〜）。YouTube の配信だけ動画IDで配信一覧と突き合わせる。
  Twitch・Bilibili の記録は開始時刻の照合が要るため、まだ配信一覧と結び付けていない

検算用に、TwitchTracker の公開API（直近30日の平均同接・最大同接・視聴時間）も `scrape_twitch_summary.py` で
`data/twitch_summary.json` に毎日記録しています。TwitchTracker はサイトの読み取りを禁止しており、許可されているのは
この集計APIだけなので、配信ごとの一覧ページは読みません。

### Twitch APIキーの登録方法

2026-12-09 に同接の取得元を Shadowverse Vision に切り替えたため、現在は登録不要です。

1. Twitch アカウントで2段階認証を有効にする（アプリの登録に必要）
2. https://dev.twitch.tv/console/apps を開き「アプリケーションを登録」
   - 名前: 任意（他と重複しない名前）
   - OAuthのリダイレクトURL: `http://localhost`
   - カテゴリー: Analytics Tool
   - クライアントのタイプ: 機密保持
3. 作成後「管理」を開き、クライアントIDを控える。「新しい秘密」を押してクライアントの秘密を控える
4. GitHub の Settings → Secrets and variables → Actions で `TWITCH_CLIENT_ID` と `TWITCH_CLIENT_SECRET` を登録する

### Bilibili の投稿動画（scrape_bilibili.py / data/bilibili_videos.json）

`players.csv` の `bilibili_url`（`https://space.bilibili.com/{ユーザーID}`）がある選手が対象です。
2026-11-29 時点では Mishadow51（一只小吾影、ユーザーID 169172902、配信ルーム 22485982）だけです。
公式の選手ページ（ps.shadowverse-wb.com/26-27/teams/mishadow51）に載っているリンクで本人と確認しました。

- 本人が投稿者の動画に加え、本人が共同クレジット（staff）に入っている動画も数える。毎週の環境考察動画は
  投稿者が別の人（英梨梨的男友）で、Mishadow51 は「配音」として入っている。数えることは 2026-11-29 に決定
- タイトルが【直播回放】で始まる動画（ライブ配信の録画）は `kind` を `live_replay` にして投稿動画には数えない
- 動画一覧は wbi署名つきの API で取る。海外のサーバーからは弾かれることがあり、その場合は前回までに見つけた動画の
  再生数だけを更新する（新しい動画は一覧が取れた日に入る）。2026-11-29 時点の25本は手元で確認した値を入れてある
- 実際には動画ページの取得も Actions からはほとんど通っていない（2026-12-12 に確認）。11-29 以降に再生数が更新されたのは
  25本中4本だけで、12-07 以降は1本も取れていない（1本も取れない日はファイルを書き換えない）。原因はログで確認する必要がある
- そのため 2026-12-17 から、貢献度の Bilibili の投稿動画の再生数は、`data/vision_channels.json`（Shadowverse Vision の集計、
  `scrape_vision.py`）の方が新しければそちらを使う。Vision の数字は記録開始（2026-06-21）以降に投稿された動画の合計で、
  こちらの集計（7月11日以降、共同クレジットを含む）と範囲が少し違う。貢献度ページの内訳と出典にどちらを使ったかを出す

## Twitch・Bilibili の配信の取り込みについて（import_twitchtracker.py / other_streams.py）

2026-11-30 から、配信ランキング・選手詳細の配信分析・比較の表・貢献度に、YouTube 以外の配信も入れています。

- Twitch: `data/twitch_streams.json`。TwitchTracker の配信一覧ページ（`https://twitchtracker.com/{ログイン名}/streams`）の
  HTML を利用者が保存し、`python scripts/import_twitchtracker.py <HTML>` で取り込む。ページのHTMLにはページ送りの先も含めた
  全配信が入っている。HTML内の開始時刻は UTC。TwitchTracker は自動での読み取りを禁止しているため、自動取得はしない。
  2026-11-30 時点では Chappy（chappy916）の466本（2025-04-29〜2026-11-29）。同時配信の選手も同じ手順で足せる
- 取り込んだ最後の配信より後は、配信中に記録した同接（`data/live_sessions`、`poll_live.py`）の Twitch の配信で続きを足す
  （2026-12-17〜。`other_streams.py`）。平均同接と配信時間が TwitchTracker と同じ形で取れるので、同じ換算式で再生数にする。
  記録率（coverage）が0.5未満の配信は使わない。同接の記録に Twitch が入ったのは 2026-12-09 からなので、Chappy の
  11月29日〜12月4日の5本は、TwitchTracker の HTML を取り込み直さない限り入らない
- Twitch の再生数は換算値（画面では※付き）。`scripts/fit_twitch_conversion.py` が、YouTube だけで配信している選手27名の
  2026-07-11〜10-15 の配信から次の式を求め、`data/twitch_conversion.json` に書く（決定係数 0.967）。
  `log10(1本あたり再生数) = 1.7166 + 0.8241 × log10(平均同接) + 0.2820 × log10(1本あたりの配信時間〔時間〕)`
  平均同接は shadowverse-reference.com の視聴時間 ÷ 配信時間。Chappy の同期間の値（29,989時間）は TwitchTracker の
  平均同接×配信時間の合計（30,054時間）と一致しており、同じ「同接×時間」の数字と確認した
- Bilibili: `data/bilibili_videos.json` のライブ配信の録画（【直播回放】）を、タイトルの「2026年11月01日12点场」（北京時間）で
  配信1回にまとめる。Bilibili は過去の配信の視聴者数を公開していないので、再生数は空（配信本数・配信時間だけに数える）
- 選手詳細の配信分析で、Twitch の配信を取り込んでいない同時配信の選手には、`data/twitch_summary.json`（TwitchTracker 公開APIの
  直近30日の集計）を1行で出す
- 公開用のファイルは `streams/twitch_{ログイン名}.json`、`streams/bilibili_{ユーザーID}.json`。`streams/index.json` に
  配信データのあるチャンネルの一覧を書き、選手詳細は無いファイルを読みに行かない

## Shadowverse Vision のページの集計について（scrape_vision.py）

2026-12-17 から、Shadowverse Vision（https://shadowverse-vision.com/ 、非公式ファンサイト。robots.txt は全ページ許可）の
ページに入っている集計を毎日記録しています。公開APIは配信状況の `/api/live` だけなので、ページの HTML（Next.js の
`self.__next_f.push(...)` に入っているデータ）から読みます。ページの作りが変わって取れないときは、既存のファイルを残して終わります。

- `data/vision_channels.json`: 配信ステータス（`/streams`）の各チャンネル（YouTube・Twitch・Bilibili）の集計。フォロワー数、
  配信時間・配信本数・配信日数・配信の再生数、動画本数・動画の再生数（それぞれ7日・30日・記録開始〔2026-06-21〕以降）。
  `followers` にチャンネルごとのフォロワー数を日ごとに残す。選手詳細のグラフの「Twitchフォロワー数」「Bilibiliフォロワー数」と、
  貢献度の Bilibili の投稿動画の再生数に使う
- `data/vision_events.json`: 日程・出演カレンダー（`/schedule`）の、試合以外の予定（大会・番組・ゲスト出演・イベント・
  公開スクリム・コーチング配信など）と出た選手・役割。一度取れた予定はページから消えても残す。貢献度の
  「チーム活動」「チーム横断」に使う（「チーム活動について」）
- 「動画の再生数」は、その期間に投稿された動画（ライブ配信以外。ショートを含む）の今の再生数の合計で、期間中に増えた再生数
  ではない。こちらの貢献度の「投稿動画」「ショート」と同じ動画を数えているので、貢献度に別の項目としては足していない
- 調べたが使っていないもの: ゲーム内レート（`/rating`。svlabo のランクマッチ上位100名の記録と同じ）、ファンアート
  （選手のひも付けが無い）、リーダースキン、デッキ傾向、プレーオフ進出予想

## チーム活動について（team_activity.py / data/team_activity.json）

2026-12-08 から、貢献度に「チーム活動」（5点）と「チーム横断」（3点）を加えています。対象は最終ドラフトの翌日
（2026-06-22）以降。貢献度ページに、チームごとの件数と点数（チームの活動点）と、判定した活動の一覧を出しています。

- チーム活動: 同じチームの選手が2人以上出た配信（同じチーム・同じ日の配信は何本あっても1件）、チームの公式YouTubeの
  シャドバの動画・配信（1本1件）、チームのイベント（`team_events`、手入力）
- チーム横断: 他チームのPS選手が出た配信（同じ日・同じチームの組み合わせは1件）、外部大会のコーチ・解説や
  公式の場への出演（`cross_events`、手入力。第2回CRSLのコーチ・解説、RAGE STのパブリックビューイングのゲストを入力済み）
- Shadowverse Vision の出演カレンダー（`data/vision_events.json`、`scrape_vision.py`。2026-12-17〜）の予定も足す。
  予定のチーム（Vision の `teams`、または予定名に出てくるチーム名）と同じチームの選手はチーム活動、それ以外はチーム横断。
  選手が載っていないチーム同士の予定（公開スクリム）はチーム横断としてチームだけに数える。ミラー配信、役割の無い出場
  （大会に選手として出たもの。大会の成績は別の項目）、`vision_skip_events` に書いた予定（手入力の `cross_events` と同じもの）、
  同じ選手が同じ日にほかの活動で数えられている分は数えない
- 判定（`team_activity.py`）:
  - 一緒に出ている選手は、タイトル・概要欄の選手名と @ハンドル（`player_handles` と players.csv の x_handle）で拾う
  - タイトルの名前は、「w/」「with」「ゲスト」の後ろ、「〇〇さんと」「〇〇さんから」「〇〇さんに教わる」の形、
    または「スクリム」「ルムマ」「座談会」「ラジオ」などがあるときだけ数える（対戦相手の話や一人の応援配信を除くため）
  - 「チーム配信」「公開チーム練習」「メンバー全員」などがあるタイトルはチーム活動に数える
  - 公式戦を観る配信（ミラー・同時視聴・観戦など）は、タイトルだけで判定し、チーム横断には数えない
  - シャドバ以外のゲームの配信（APEX、Among Usなど）は数えない
  - 概要欄に毎回入っている名前（チャンネルの配信の4割以上）は、メンバー紹介とみなして数えない
  - 他チームとの配信は、同じチームの選手が一緒でもチーム横断だけに数える（「チーム配信」などがあるときは両方）
- 概要欄: `scrape_streams.py` が2026-06-22以降の配信の概要欄を `data/stream_descriptions.json` に保存する（APIの追加消費なし）。
  取得前はタイトルだけで判定する
- チーム公式YouTube: `scrape_team_channels.py` が `team_channels` のチャンネルを毎日取得し `data/team_videos.json` に保存する。
  Crazy Raccoon はハンドル（`CrazyRaccoon406`）で引くが、正しいか未確認。レバンガ北海道は公式チャンネルが見つかっていない
  （チーム配信は選手のチャンネルで行っている）
- 誤判定は `exclude_video_ids` に動画IDを入れて除く。シャドバの動画なのに判定されないチーム公式の動画は `force_team_video_ids` に入れる

## players.csvについて

もともとのplayers.csvは`2026ps-fixed/data/teams.json`（初期にいただいたファイル）から
抽出したものでしたが、そこに入っていたyoutube_urlは古い/一部欠落している状態でした
（Mishadow51, monakawan, 山田レクイエム, Stylish_dekoの4名は本来YouTubeチャンネルを
持っているのに空欄になっていた）。

現在のplayers.csvは、実際に配信活動状況をshadowverse-reference.comで全選手分確認し直し、
そこで使われているYouTubeチャンネルID（`/channel/UCxxxx`形式）に統一しています。
併せてtwitch_url列を新設し、Twitchでも配信している8名（ねぎま、glory、Toby、もっちゃま、
ぱらちゃん、折り紙、Chappy、Stylish_deko）のTwitch URLも入れてあります（Chappyのみ
YouTubeを持たずTwitchのみ）。

さらに`ps_slug`列を追加し、公式サイトの選手個人ページURL（`ps.shadowverse-wb.com/26-27/teams/{ps_slug}`）
のスラッグを37名分保持しています。`scrape_player_images.py`が選手写真を取得する際に使います。

2026-11-29 に`bilibili_url`列（`https://space.bilibili.com/{ユーザーID}`）を最後に追加しました。今は Mishadow51 だけです。
同日に公式の選手ページのリンクを全員分確認したところ、Twitch のリンクがあるのは glory・Toby・ぱらちゃん・折り紙・
Chappy・Stylish_deko の6名でした。ねぎま（negima_svwb）ともっちゃま（mocha__mocha__）は公式ページに Twitch の記載が
ありませんが、本人のチャンネルとして players.csv に残しています。

## history.csv のスキーマ

| 列 | 内容 |
|---|---|
| date | 取得日（JST） |
| team_tag | チーム略称（CR/ZETA/DFM/VRL/MRG/RC/RDL/LVH） |
| player_name | 選手名（players.csv基準） |
| metric | 指標名（followers, youtube_subscribers, stream_duration, watch_time, video_view_count, video_upload_count など。svlabo.jpを手動で取り込んだ場合は cr_rank_エルフ 等も入る。PS戦績はhistory.csvには入らず match_results.csv 側） |
| period | 期間キー（current, jul_early_2026, cumulative_to_date, 隔週ラベルなど） |
| value | 数値 |

選手詳細ページ（`player.html`）の折れ線グラフは、上記のうち「推移として見る価値が薄い/
変動が少ない」ものを除いた followers・youtube_subscribers・stream_duration の3つだけを
デフォルトで表示しています。watch_time（視聴時間）・video_view_count（累積再生回数）も
継続的に伸びる指標として表示候補になり得るので、必要であれば追加できます。

## 次にやると良さそうなこと

- 過去分のバックフィル（shadowverse-reference.comの隔週データは4月前半まで遡れるので、
  初回だけ手動でperiodループを回して過去分を先に埋めておくと、公開初日からグラフに厚みが出る）
- PS戦績のクラス別勝率など、history.csvを使った追加集計ページ
