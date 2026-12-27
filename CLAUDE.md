# CLAUDE.md — svps-tracker 引き継ぎ書

このファイルは、**新しいセッション（Cowork / Claude Code）に作業を引き継ぐための唯一の入口**です。
このリポジトリで作業を始めるAIは、他の何よりも先にこのファイルを最後まで読んでください。

- 公開サイト: https://hirobosu-staff.github.io/svps-data/
- リポジトリ: `hirobosu-staff/svps-data`（ローカル: `C:\Users\mgtfu\Documents\GitHub\svps-data`）
- 目的: Shadowverse Premier Series 26-27 の選手・チームデータを毎日自動収集し、GitHub Pages で公開する
- 技術的な詳細（各スクリプトの仕様、スキーマ、設計理由）は **`README.md`（644行）** に全部書いてある。
  このファイルは「**どう振る舞うか**」と「**過去に何をやらかしたか**」を引き継ぐためのもの。

---

## 0. セッション開始時にやること

1. このファイルを読む（「0.5 作業の状況」で、push 済みのものと残っている作業を確かめる）
1.5 共有フォルダー `Claude outputs/共有/` の `連絡帳.md` で、「選手データ」宛ての【未対応】と、`配信・動画制作/作業内容.md` を読む（2026-12-24〜。
   配信・動画制作の自動化計画のチャットとのやり取りの場所。決まりは `Claude outputs/共有/README.md`）
2. `README.md` の目次（`grep -n '^#' README.md`）を見て、触る領域の節だけ読む
3. ユーザーの依頼を実行する。**リポジトリのファイルは直接編集する**（後述）
4. 作業を終えるときに「0.5 作業の状況」を書き直す。配信・動画制作に関わる変更をしたときは、共有フォルダーの
   `選手データ/作業内容.md` を書き直し、`選手データ/data`・`csv`・`images` を新しくし、`連絡帳.md` に書き足して、利用者に「連絡帳に書いた」と伝える

---

## 0.5 作業の状況（2026-12-24 時点。作業を終えるたびにここを書き直す）

久しぶりに作業を再開したときに、どこまで済んでいるかをここで確かめる。「push 済みか」は、利用者の了解を得て `git status`・`git log` で
確かめるか、GitHub 上のファイルと手元のファイルを比べて判断する（raw.githubusercontent.com から取れる）。

### 公開済み（2026-12-22 までに push）

- 選手詳細の配信分析（横軸を日付に、配信ごとの平均同接のグラフ）、トップページの変更履歴、Pages のデプロイの分割
- Shadowverse Vision の取り込み（`scrape_vision.py`。出演カレンダー、Twitch・Bilibili のフォロワー数、Bilibili の投稿動画）。
  2026-12-22 の毎日の更新で `vision_channels.json`・`vision_events.json` がコミットされたことを確認済み
- Chappy の Twitch の配信を同接の記録で自動で足す、貢献度の智念せいらのランクマッチ3倍・世界大会・Japan Wildcard Qualifier
- チームバトルの担当デッキ（`team-stats.js`）、チーム成績の画像（まとめ版 `team-summary.html`・詳細版 `team-card.html`）

### 手元で変更済み・まだ push していないもの（2026-12-22 の自動取得の点検）

- `scripts/scrape_svlabo_ranks.py`: データファイル名の枝番（`rank_261126_1.js`）を受け付ける。11-25 から毎日失敗していた
  （push 済み。12-22 の push での取得で「ニーゲルヘリア神殺事件 前半戦」713行が入ったことを確認済み）
- `.github/workflows/daily-update.yml`: 1日3回起動し、その日（日本時間）の更新が済んでいなければ取得する `check` ジョブ。
  コミットのメッセージの日付を日本時間に
- `scripts/scrape_x.py`: 二巡目でも取れない選手を、5分空けて最後にもう一度試す
- `daily-update.yml`: 利用者が main に push したときも取得する（`push` トリガー）。データのコミットの push が拒否されたときだけ、取り込んでから push し直す
- `site/team-card.js`: まとめ版の画像の大きさを、人数によらず 1200×1600 で一定に。使用クラスをアイコンの右下に回数を添える形にし、7クラス全部が必ず入るように（まとめ版・詳細版とも）
- `daily-update.yml`・`deploy-pages.yml`: concurrency を、取得は "daily-update"、公開（deploy ジョブ）だけ "pages" に分けた。
  12-22 に、取得中の push で起動した取得が deploy-pages.yml の待ちに押し出されて取り消された（待ちは1グループに1つまで）
- `data/contribution_manual.json`: `expansion_labels` に「ニーゲルヘリア神殺事件」=第10弾。無いと貢献度のランクマッチの欄が期間名のまま出る
- README・CLAUDE.md
- PS予想企画の結果発表の準備のページ（`site/yoso/` 新規4ファイル、`beyond.html` の入口のリンク）

### 手元で変更済み・まだ push していないもの（2026-12-23〜24。push されたかは GitHub 上で確かめる）

- 貢献度: 世界大会・ランクマッチ（8点、log）・チーム活動（チームと個人を分けた）の配点、順位の毎日の記録
  （`record_contribution.py`・`contribution_totals.js`・`contribution_history.csv`、daily-update.yml に記録の手順）
- 個人比較（`review.html`・`build_review.py`）、月間指標ランキング（`monthly.html`・`build_monthly.py`）、グラフの出来事の印（`common.js`）
- 配信で使うデータ `data/broadcast.json`（`build_broadcast.py`。画面は別のところで作る。作るかどうかの最終判断は利用者）
- サイトの見直し（12-24）: 個人比較の値の折り返しと整数表示、スマホの期間比較と順位表のロゴ、貢献度のチーム略称をサイト共通の
  VRL・RC・RDL に、ナビに「個人比較」、変更履歴、配信ランキングの選手別15人・配信20本で畳む、配信の期間の書き方をそろえた、
  全ページに共有用の情報（OGP。画像は `site/images/og.png`、URL は https://hirobosu-staff.github.io/svps-data/）
- 貢献度に全ビヨンド（プロ入り後4点・前1点）。空白の第10弾前半戦の全ビヨンドは、期間が終わってデータに入るまで足さない（利用者の指示）
- チームの年表（`timeline.html`・`build_timeline.py`・手入力 `data/team_timeline.json`）、チーム成績の横長（16:9）画像（`team-summary.html?format=wide`）
- 貢献度の個人のチーム活動は、参加件数を対数で比べる元の式（配点 `TI` 5）に戻した（2026-12-25 利用者の指示。出た割合の式では、一番多く開いている Era53 が1.75点しか入らなかった）。チームの補正の式（活動した日数・週の割合・出た割合）は 12-24 のまま
- 主催（自分で開いた大会・リーグ。`players[].organized`、1件8点。2026-12-25 に利用者の指示で10点から下げた）。Era53 の Bo3リーグ5回目と Spicies の MRG Spicies 海賊杯を入れた（2026-12-25 利用者の指示）。利用者は Era53 を2位くらいと考えている（今は3位、90.4点。2位 glory 95.4）
- 個人比較の文は自然な日本語にする（2026-12-25 利用者の指摘「日本語が下手すぎる」）。項目名に括弧で期間や集計方法を詰め込まない（説明はページ下に書く）。順位は「〇人中〇位タイ（記録のない〇人を除く）」、0 は「記録なし」
- 項目名は、ぱっと見て何の数字か分かる言葉にする。「フォロワーの定着」「大当たり度」のような造語はやめる（2026-12-25 利用者の指示。「フォロワー100人あたりの配信1本の再生数」「一番再生された配信がふだんの何倍か」に直した）
- 配信は、チームのほかの選手と比べた課題も出す（2026-12-26 利用者の指示。減点ではなく個人比較の課題に入れる。特に Hirobosu）。比べる相手はチームの上位2人（本人を除く）の平均で、その半分に届かない配信の項目（上位は問題ないことが多いため。2026-12-26 利用者の指示）。本人が上位2人なら出さない。全体の順位は見ない
- 個人比較の選手の選び方は、セレクトボックスに加えてチームのボタンと選手のボタン（2026-12-25 利用者の指示）
- チームを脱退した選手は消さずに残し、名前に「脱退」を付けて薄くする（2026-12-25 利用者の指示。Winter が Crazy Raccoon を脱退）。`site/common.js` の `DEPARTED_PLAYERS` に足すと全ページに効く（選手名のリンクを見て印を付ける）。年表には `data/team_timeline.json` に脱退の出来事を足す
- 貢献度ページの「評価の基準」（`site/contribution.js` の `criteriaHTML`。配点は weights から読む。2026-12-25 利用者の指示）。配信用スライドの1枚目にも使うので、配点や分類を変えたら共有フォルダーの `選手データ/評価基準_スライド用.md` も直し、連絡帳に書く
- 選手詳細ページの「自分で起こした企画」（`data/player_initiatives.json`、手入力。2026-12-25 利用者の指示）。自分で主催・企画したものだけを入れる。公式への出演、他人の企画への参加、どちらが持ちかけたか分からないチームの対抗戦は入れない。点には関係しない
- 海外の選手の国内活動（貢献度の項目「国内活動」と個人比較の「国内での活動」。`contribution_manual.json` の `players[].domestic`。2026-12-24〜）。**今季（7月以降）の活動だけを入れる。前作や過去の実績は入れない**（2026-12-24 利用者の指示）。
  利用者の考え: 採点が日本基準に寄りすぎているので、海外の選手は本国での活動で評価する。Mishadow51 の配信は本国基準（Bilibili の投稿動画を日本のライブ配信と同じ枠で採点）、
  MingiGod は海外の公式大会（International Wildcard Qualifier 2026 準優勝）を大会加点に、韓国での出演を国内活動に入れた
- PS選手のレートの計算（`scripts/build_rating.py`・設定 `data/rating_settings.json`。Glicko）。**サイトには出さず、配信・動画制作とも共有しない**（2026-12-24 利用者の判断）。build_site_data.py からは呼ばない。手元で見るときは `python scripts/build_rating.py 〈出力先〉`
- `.gitignore` に `Claude outputs/`。すでに入っている分は利用者が `git rm -r --cached "Claude outputs"` で外す
- 利用者に削除を頼んでいるもの: `Claude outputs/` の確認用の一時ファイル（`site/stream.html` は 12-24 に削除済み）

### push した後に確かめること

- 1日3回の起動のうち、2回目以降が `check` ジョブで止まり、取得が1日1回になっているか（Actions の一覧で scrape-and-update が skipped）
- Annotations の「Process completed with exit code 1」が1件（Bilibili）に減るか
- push したときに Daily stats update が動き（event が push）、データのコミットが入るか

### 利用者の判断・作業待ち

- PS予想企画（`site/yoso/`）で、予想者本人だけが自分の買い目を確認できる機能（2026-12-23 保留）。Xのアカウント名だけでは本人確認にならない。
  検討して見送った案: 確認コードをXのDMで送る（凍結のリスクがあるので使わない）、自己紹介文に一時的にコードを入れてもらいサーバーで確かめる（不採用）、
  Xでログイン（X の開発者登録が要る）、来シーズンから送信時に確認コードを発行する。静的なページだけで確認すると突破できるので、確認はサーバー側で要る

- 12-01・12-09 の日次の記録（Xフォロワー数・YouTube登録者数）が抜けている件は、利用者の判断で対応しない（2026-12-25）。今後は話題に出さない

- `scrape_bilibili.py` が Actions から取れない原因（「Fetch Bilibili videos」のログが要る。Vision で代わりは取れている）

### 次の予定

- 第12節は 2026-12-27。アワードは第10弾の分が出たら `contribution_manual.json` の `awards` に足す（12-22 時点で未発表）
- 新しい弾が出たら `expansion_labels` に足す（第11弾の名前と開始日を確かめる）

## 1. 絶対に守るルール

これは好みの問題ではなく、**過去に実際に事故が起きた結果として決まったルール**です。

### 1-1. git コマンドは、実行する前に利用者に確かめる（2026-12-24 に変更）

> 「必要なgitコマンドは使っていい。一応確認はしてほしい。確認なしの実行はなしというルールに変更しよう。」

必要な git コマンドは使ってよい。ただし**実行する前に、何をするか（コマンドと対象）を利用者に伝えて了解を得る**。確認なしでは実行しない。
利用者が「今できることはやっていい」のように、その場の作業をまとめて了解したときは、その作業の範囲で実行してよい。

以前は全面禁止だった。過去に `.git/index.lock` を残して利用者の `git pull` を壊したため。次を守る。

- このパソコンの作業用の環境（device_bash）は、削除の許可が無いと git が自分のロックファイル（`.git/*.lock`）を消せず、残ったロックで次の git が失敗する。
  git を使う前に、削除の許可があることを確かめる。失敗したら `.git/*.lock` が残っていないかを確かめ、残っていれば利用者に伝える
- 利用者が手元で git を使っている最中に重ねて実行しない
- `git push --force`・`git reset --hard`・`git clean` など、取り消せない操作はしない
- コミットする前に `git status` で対象を確かめ、`site/yoso/submissions.csv`（予想企画の応募データ）やパスワード・キーが入っていないことを確かめる

### 1-2. commit と push は利用者が行う（2026-12-26 に変更）

> 「コミット機能消していいや。必要ない」（2026-12-26）

> 「やれるならコミットプッシュしておいて これからは頼んだ時だけチャレンジして で、内容は詳しく書かなくていい アルファベット数文字だけランダムに書いて、詳細欄っぽいところは空欄でいい」（2026-12-27）

ふだんは commit と push はしない。作業が終わったら、変えたファイルを伝えて「コミットとpushをお願いします」で締める。利用者に頼まれたときだけ commit と push を試す。そのときのコミットメッセージは英字の数文字（ランダム）だけにし、本文は空にする。12-24〜25 に、了解を得て自分で commit し、利用者のパソコンの GitHub Desktop を画面操作で動かして push する方法を試したが、利用者の判断でやめた（画面操作はしない）。

この作業用の環境（device_bash）で git を使うときの注意（2026-12-24 に確かめた）:

- **この環境（device_bash）からは push できない**。Cowork の制限で、GitHub へは clone・fetch・ダウンロードだけが通る（push は 403）
- **push は、利用者のパソコンの GitHub Desktop を画面操作で動かすとできる**（2026-12-27 1時半、画面がロックされた状態で、背景の操作で「Push origin」を押して push できた）。アプリの id は app-4.0.1 の下の githubdesktop.exe。頼まれたときだけ使う。画面のロックが本当にかかると（12/27 3時半以降）、ボタンは押せなくなる。操作の許可は2時間使わないと切れ、許可し直すには利用者の確認が要る
- **必ず `git -c core.autocrlf=true` を付ける**。利用者の Windows の git は autocrlf が有効で、作業ツリーの data/ のファイルは CRLF。
  付けないと 860件ほどのファイルが「変更あり」に見え、そのまま commit すると改行だけの差分が大量に入る
- この環境には git の名前・メールの設定が無い。commit するときは利用者の名前で `-c user.name=uthomeless-re -c user.email=uthomeless@gmail.com` を付ける
  （設定ファイルには書かない）。メッセージの最後に Co-Authored-By と Claude-Session の行を付ける
- 利用者の手元より先に進んでいないか、`git fetch` のあと `git status -sb` で確かめる。遅れていれば `git merge origin/main` してから commit を積む

### 1-3. ファイルを提示するのではなく、リポジトリを直接書き換える

> 「毎回ここにファイルをコピーしてるのがめんどくさいという話をしている。理解しろ。」

`C:\Users\mgtfu\Documents\GitHub\svps-data` 配下を Write / Edit で直接編集する。
outputs フォルダに作ってから提示する、という流れは取らない。

### 1-4. 変更したファイルは**全部**報告する

> 「どこに何を追加した？なぜここにないファイルも更新されている？意味の分からないことは言うな」

14ファイル変更して7ファイルしか報告しなかった事故がある。触ったものは漏れなく列挙する。

### 1-5. スマホ対応で PC 版の表示を変えない

> 「PC版の表示は全く変更せずにスマホでも見れるように対応してほしい」

スマホ対応は `site/style.css` 末尾の **`@media (max-width: 768px)` ブロック1つだけ**に閉じ込める。
このブロックの外を触ったら PC 表示が変わったということなので、やり直す。

### 1-6. 敬語を使う

> 「いや敬語使えやボケ」

ユーザーの口調に合わせて崩さない。常に敬語。

### 1-7. リポジトリを「一度消してから入れ替える」操作をしない

過去に実データ（history.csv・選手写真・試合結果）を複数回消している。
`README.md` の「【重要】既存リポジトリを更新するときの注意」を参照。
`data/history.csv` `data/match_results.csv` `data/battle_details.csv` `data/schedule.csv`
`data/result.json` `data/player_images.json` `data/snapshots/` `site/images/players/` は
**Actions が書き込む実データ**なので、一括上書きの対象に入れない。

### 1-8. Svelte のハッシュ付きクラス名をセレクタに使わない

公式サイト（ps.shadowverse-wb.com）は 2026-08-27 に Svelte で作り直された。
`svelte-1a2b3c` のようなクラス名はビルドのたびに変わるので、**絶対にセレクタに使わない**。
構造的なクラス名（`.battle-card`, `.rounds-list__item` 等）だけを使う。

### 1-9-0. 新しい見た目 v2 を試している（2026-12-27〜）

> 「一度これみて大幅にUI変えてみて でも前のバージョンにすぐ戻せる用意はしておいて」（2026-12-27。公式のデザインシステムの決まりに沿って UI を作る、という X の投稿を見せられて）

- `site/theme-v2.css` を、各ページ（team-card.html・team-summary.html・matches.html 以外）の style.css の直後で読み込んでいる。最初は IBM Carbon を主軸に大きく変えたが、利用者「いいとこ取りで一部元に戻すか 幅の変更とかは正直やりすぎない方がいい」「サイトらしさも戻してね」（同日）で、紺の表の見出し・英字の大見出し・字体・本文の幅・上の帯・区切りの見出し・要約の札は元に戻した。残したのは、4px・8px の間隔の刻み、押す所の高さ 40px、表の行の高さ、キーボードで選んでいる所の枠だけ
- **元に戻す方法**: theme-v2.css の中身を空にする（または各ページの theme-v2.css の link を消す）。style.css は変えていないので、それだけで前の見た目になる。ページの URL に `?theme=v1` を付けると、その画面だけ前の見た目で見られる
- 下の 1-9 の決まりはそのまま有効。theme-v2.css は余白と高さだけを足している

### 1-9. 見た目の方針

ページや画像の**背景は白**にする。背景が黒いのは嫌われる。ヘッダーのような一部分が濃い色なのは構わない（今の濃紺のヘッダーはそのままでよい）。
文書や画面に絵文字・矢印・「例:」の例示を書かない。
**見出し・項目名・ボタン・選択肢・凡例・変更履歴に、括弧の補足（「（課題と全項目のアベレージには入れない）」「（7月11日のPS開幕から）」のようなもの）を付けない**（2026-12-26 利用者の指摘「補足が全部うざい」。前にも言われていた）。期間や集計の説明が要るなら、ページ下の説明文にまとめる。件数・人数・チーム名のような値の括弧は構わない

**スポーツの公式サイトを参考にした、平らで締まった見た目**にする（2026-12-25 に利用者から全面的に任された。調べた内容は `Claude outputs/デザイン調査_2026-12-25.md`）。
中途半端な丸み・影・浮き上がる動きなどの「AIっぽさ」は使わない。ただ平らにしただけでは「すべてが普通で手抜き」と言われたので、読みやすさを落とさず目印を持たせる。
- 色はプレミアシリーズ公式に合わせて紺（`--navy` #1b215b）と金（`--gold` #c99a3e）。紺は見出しと表の見出しの帯、金は線と目印だけ（金は字に使わない。小見出しの字は `--gold-dark`）
- 全ページの上に、英字の大見出しと日本語の小見出し（`<div class="page-head">`。header と main の間）。新しいページにも必ず付ける。ページの中に同じ名前の見出しを重ねない
- 角の丸みは使わない（`style.css` 末尾の「デザインの方針」で、全要素の `border-radius` と `box-shadow` を打ち消している。読み込み中の回転する印だけ丸）。楕円形のボタン・チップも作らない
- 開閉の印は回転する三角（▼）のまま。「＋」「－」にしたら利用者に戻すよう言われた
- 表: 見出しは紺の帯に白い太字、行は細い線。縞模様と見出しの下の濃い線は、見にくいので使わない
- 順位表・チーム戦績のように行を並べるものは、間を空けずに積んで1枚の表に見せる。順位表の4位と5位の間に「PLAYOFF LINE」の金の線
- 区切りの見出しは、金の縦の線と紺の太字（`.contrib-title` などの決まったクラス。新しい見出しもそのどれかを使う）。数字の札は上に紺の線と大きな数字
- 書体: 英字の大見出しと大きな数字は Barlow Condensed、表の数字は Inter Tight（チーム成績の画像と同じ）。日本語は端末の字体
- 字の大きさ: 本文 15px、補足の文 13px、表 14px（スマホ 13px）、表の見出し 12px（スマホ 11px）。12px より小さい補足は作らない
- 勝ち・負けは、チーム戦績の節の行だけ塗りつぶした四角に白い字。勝ちが縦に続く表（節別結果）は薄い色の札
- 選んでいるボタン・タブは紺（チームを選ぶものはチームの色）。チーム成績の画像のページだけ、画像と同じ深緑（#00463c）。JS で `background:var(--accent)` を書いた切り替えボタンも、style.css で紺に直している。文字を打つ欄は select と同じ枠
- 貢献度のグラフの色は6つの分類にまとめる（PS／配信／大会／ランクマッチ〔全ビヨンドを含む〕／活動〔チーム活動・チーム横断・国内活動〕／その他〔note・表彰・補正〕。2026-12-25 利用者の指示）。項目を足しても色は増やさず、どれかの分類に入れる。項目ごとの点は「点数の計算」の表で分けて出す。色合いは分類をまとめる前の色（PS #2A78D6・配信 #EB6834・大会 #0D366B・ランクマッチ #D55181・活動 #2BA3B8・その他 #8B5CC9）。こちらで選んだ落ち着いた色は「気に食わない」と言われたので使わない
- 新しいページや部品もこの決まりに合わせる。ページの `<style>` に丸みや影を書いても打ち消されるので、最初から書かない

---

## 2. 作業環境

| 項目 | 値 |
|---|---|
| ローカルリポジトリ | `C:\Users\mgtfu\Documents\GitHub\svps-data` |
| 公開URL | https://hirobosu-staff.github.io/svps-data/ |
| 自動実行 | GitHub Actions `daily-update.yml`。**1日3回（06:17・12:17・18:17 JST）起動し、その日の更新がまだなら取得**（`check` ジョブ。2026-12-22〜。GitHub 側の遅れで日付を跨ぎ、記録が抜けたため）。**利用者が main に push したときも必ず取得する**（2026-12-22〜） |
| サイトのみ再デプロイ | `deploy-pages.yml`（`site/**` 等の push がトリガー） |
| 改行コード | Actions が書く `data/` のファイル（players.csv 以外）は **CRLF**。`site/` `scripts/` `.github/` `*.md` と `data/players.csv` は **LF**。書き換え時は元の形式を維持すること |

**動作確認は公開サイトで行う。** ローカルの `file://` ではなく
`https://hirobosu-staff.github.io/svps-data/` を見る。ユーザーの指示:

> 「ローカルじゃなくてこっち使って」

スマホ表示の確認は、内蔵ブラウザの `resize_window preset: mobile` を使う。
Chrome のウィンドウリサイズでは viewport が変わらず確認にならない（実際に失敗した）。

---

## 3. システム全体像

```
 [取得元]                          [スクリプト]                        [データ]                [表示]

 shadowverse-reference.com  ──→  scrape_reference.py        ─┐  （取得元が10月中旬に更新停止。2026-11-04に自動実行から外した）
 （非公式ファンサイト）                                        │
 FxTwitter API (無料・非公式) ──→  scrape_x.py              ─┤  （Xフォロワー数。2026-10-28〜）
 YouTube (API or スクレイプ) ──→  scrape_youtube.py          ─┼→ snapshots/*.json
 YouTube（ライブタブ＋Data API）──→ scrape_streams.py ──────────────→ data/streams.json（配信1本ごと）
                                                             │        │
 ps.shadowverse-wb.com      ──→  scrape_ps_results.py       ─┘        │ update_history.py
 （公式・Svelte製SPA）                                                 ↓
                            ──→  scrape_result.py           ─────→ data/history.csv    ─┐
                            ──→  scrape_schedule.py         ─────→ data/result.json    ─┤
                            ──→  scrape_player_images.py    ─────→ data/schedule.csv   ─┼→ site/*.html
                                                            └────→ data/match_results.csv│   (common.js)
 svlabo.jp                  ──→  scrape_svlabo_battle_details.py ─→ data/battle_details.csv
 （非公式・FC2ブログ）        ──→  scrape_svlabo_ranks.py      ─→ data/svlabo_leaderboards.csv（毎日自動。11-04〜11-16は文字コードと変数名の誤りで毎日失敗、11-17修正）

 公開時（Pages のビルド）: build_site_data.py が timeseries.json / stream_stats.json / streams/*.json / stream_ranking.json / contribution.json を _site/data に作る
 （リポジトリには入れない。全ページが8MBの history.csv を読まずに済むようにするため）
```

### データファイルの責務

| ファイル | 中身 | 更新 |
|---|---|---|
| `data/players.csv` | 選手マスタ（8チーム37名） | 手動 |
| `data/history.csv` | 日次の数値（ロング形式 date/team_tag/player_name/metric/period/value）約8.4万行 | 自動 |
| `data/match_results.csv` | 公式戦の個人成績（1試合1行） | 自動 |
| `data/battle_details.csv` | svlabo由来の節別対戦詳細（使用クラス等） | 自動 |
| `data/result.json` | チーム順位（公式のスコアから集計） | 自動 |
| `data/schedule.csv` | シーズン日程 56行 / 14節 | 自動 |
| `data/svlabo_leaderboards.csv` | ランクマッチCRランキング（svlabo の rank_YYMMDD.js〔BOM付きUTF-16〕の tmpRanks から毎日まるごと作り直し） | 自動 |
| `data/streams.json` | YouTube ライブアーカイブ1本ごと（タイトル・開始/終了・配信時間・再生数）。1配信1行のJSON | 自動 |
| `data/uploads.json` | YouTube の投稿動画（ライブ・プレミア以外、レギュラーシーズン開始日以降）の再生数と `is_short`（180秒以下かつ縦長）。`scrape_uploads.py` が毎日取り直す。貢献度の「投稿動画」と「ショート」に使う | 自動（2026-11-17〜） |
| `data/bilibili_videos.json` | Bilibili の投稿動画（本人の投稿一覧に出る動画。共同クレジットを含む）の再生数。`kind` が `live_replay` の録画は投稿動画に数えない。`scrape_bilibili.py` が毎日取り直す | 自動（2026-11-29〜） |
| `data/live_sessions/YYYY-MM.json` | 配信中に2分おきに記録した同接から作った、配信1本ごとの平均同接・最大同接・視聴時間（YouTube・Twitch・Bilibili、アナリスト含む）。2026-12-09〜 Shadowverse Vision の `/api/live` から取得。`live-poll.yml` が約5時間45分ずつ連続で動いて actions/cache に記録し、`daily-update.yml` が1日1回取り込む。選手詳細の配信分析の平均同接のグラフに使う（YouTube の配信だけ動画IDで突き合わせる。2026-12-12〜） | 自動（2026-11-29〜） |
| `data/team_activity.json` | 貢献度の「チーム活動」「チーム横断」の設定と手入力分（対象期間、チーム公式チャンネル、選手の@ハンドル、チームのイベント、外部大会のコーチ・解説など、除外リスト） | 手入力（Claude が依頼を受けて書く） |
| `data/team_videos.json` | チーム公式YouTubeの動画・配信（`scrape_team_channels.py`、2026-06-22の7日前以降） | 自動（2026-12-08〜） |
| `data/stream_descriptions.json` | 2026-06-22以降の配信の概要欄（`scrape_streams.py`。チーム活動の判定用） | 自動（2026-12-08〜） |
| `data/twitch_streams.json` | Twitch の配信ごとの平均同接・最大同接・配信時間（TwitchTracker のページのHTMLを `import_twitchtracker.py` で取り込み）。2026-11-30 時点では Chappy のみ | 手動（利用者がHTMLを渡す） |
| `data/twitch_conversion.json` | Twitch の平均同接・配信時間を再生数に換算する式（`fit_twitch_conversion.py`）。Twitch の再生数は全ページで※付きの換算値 | 手動 |
| `data/twitch_summary.json` | TwitchTracker 公開API の直近30日の集計（検算用）。サイトの読み取りは禁止されているので一覧ページは読まない | 自動（2026-11-29〜） |
| `data/vision_channels.json` | Shadowverse Vision の配信ステータス（`/streams`）の各チャンネルの集計（フォロワー数、配信・動画の本数と再生数など）と、チャンネルごとのフォロワー数の日ごとの記録。`scrape_vision.py` がページの HTML から読む。選手詳細の Twitch・Bilibili のフォロワー数のグラフと、貢献度の Bilibili の投稿動画に使う | 自動（2026-12-17〜） |
| `data/vision_events.json` | Shadowverse Vision の出演カレンダー（`/schedule`）の、試合以外の予定と出た選手・役割。一度取れた予定は残す。貢献度の「チーム活動」「チーム横断」に使う | 自動（2026-12-17〜） |
| `data/contribution_manual.json` | 貢献度の手入力分（配点・表彰・大会・note・WGP予選・Twitch推計・svlabo上の別表記、個人の補正 `players[].adjustments`、チームの補正 `team_adjustments`） | 手入力（Claude が依頼を受けて書く） |

### ページ構成（`site/`）

| ファイル | 役割 |
|---|---|
| `index.html` | **順位表**。先頭に「次の節」パネル。チームはアコーディオン、中身は軽量な選手名リストとチーム戦績へのリンク。変更履歴（`CHANGELOG`、2026-12-12〜）は 2026-12-27 から画面に出さない（利用者「生々しくてダサいから、一旦非表示にしよう 記録は残しておいて」）。記録は `CHANGELOG` に足し続け、出すときは `SHOW_CHANGELOG` を true にする |
| `contribution.html` | **貢献度**（ナビは順位表の右）。ランキングとチーム別平均の SVG グラフ。描画は `contribution.js`、値は公開時に `scripts/build_contribution.py` が作る `data/contribution.json`（毎日自動）。手入力分（表彰・大会・note・WGP予選・配点）は `data/contribution_manual.json`。ユーザーから受賞や大会結果の追加を頼まれたら、Claude が調べてこのファイルに書く |
| `team.html` | **チーム戦績**。チームごとに14節を1行ずつ並べ、行を開くとバトル内訳（アコーディオン）。下に選手別・使用クラス別・先攻/後攻・チームバトルの担当別と担当デッキ。`?team=`。集計は `team-stats.js` |
| `team-summary.html` | **チーム成績のまとめ画像**（ナビには無く、チーム戦績の「成績を画像で見る」から入る）。順位表と各チームの成績を canvas で PNG にし、1枚ずつ、または全9枚を ZIP で保存。チームバトルは選手別の一番下に1行。描画は `team-card.js` の `drawTeamSummary()`、集計は `team-stats.js`。`?team=CR` / `?team=standings` |
| `yoso/index.html` | **PS予想企画の結果発表の準備**（2026-12-22〜）。ナビにもCHANGELOGにも出さない隠しページで、入口は BEYOND の「未来を担う自覚のない者」の名前のリンクだけ（`beyond.html` の `YOSO_ENTRY_NAME`）。企画（https://uthomeless-public-tool.github.io/2026ps/ ）の応募CSVを読み込み、途中経過・結果発表（払戻金の掲示風）・払い戻し・表彰の画像を作る。ページ全体にパスワードがかかり、応募CSVはパスワードで暗号化した `yoso/submissions.enc.json` を置く（2026-12-23〜。**パスワードはリポジトリに書かない**）。新しいCSVはページの「このCSVを暗号化したファイルを保存」で作って差し替える。暗号化していない `yoso/submissions.csv` は `.gitignore` で除外。「非公開」を選んだ人は画像で名前を出さない約束がある。計算は `yoso/yoso.js`、画像は `yoso/yoso-draw.js`、オッズは企画のサイトの写し `yoso/odds.json` |
| `team-card.html` | 上の**詳細版**（チームバトルの担当デッキの一覧と担当の列あり。`drawTeamCard()`）。まとめ版と互いにリンク |
| `players.html` | **選手一覧**。チームチップで絞り込み + 検索。`?team=` `?q=` 対応 |
| `player.html` | 選手個別（折れ線グラフ + 貢献度 + 配信分析）。貢献度欄は `contribution.js` の `renderPlayer()`。`?name=`。グラフの初期表示は X フォロワー数。配信分析は `stream-analysis.js`（期間の初期表示は「2026年6月〜」）。グラフの指標に Twitch・Bilibili のフォロワー数（2026-12-17〜、`vision_channels.json`）。再生数と平均同接のグラフは横軸が日付で、2つの横軸の位置をそろえている（2026-12-12〜） |
| `streams.html` | **配信ランキング**（ナビは選手一覧の右）。月ごとのチームランキング・選手別ランキング（全選手またはチーム内。1本あたり再生数の中央値は、ユーザーローカルの最大同接との照合で同接と最もよく一致した指標）・再生数上位50本（全体またはチーム内）・投稿動画ランキング（チーム別・選手別の動画とショートの再生数と本数、動画ごとの上位50本。`video_ranking.json`、2026-11-30〜。配信の表の幅を変えないよう別の表にしている）。`?month=YYYY-MM|all&team=`。`stream_ranking.json`（2026年6月以降の全配信）を読み、集計はページ側（無ければ streams.json から）。対象月は2026年6月以降（`build_site_data.py` の `RANKING_FROM_MONTH`。それより前は配信の多い選手の取得が欠けている） |
| `rounds.html` | 通算成績 |
| `sections.html` | 節別結果（**最新の節がデフォルト選択**） |
| `compare.html` | 比較表。`<body class="wide">` で横幅 1560px |
| `beyond.html` | BEYOND（CRランキング関連）。タブは「レート」「TOP N入り回数」「BEYOND数」。BEYOND数は同数なら**平均順位**順（前半戦と後半戦でボーダーの高さが違うため平均レートは使わない） |
| `ranking.html` | **全項目のランキング**（2026-12-25 利用者の指示「変な項目のランキングも色々見たい」）。元データは review.json。分類（おまけは「変わった記録」）・チームで絞り込み、上位5人と全員、1位の数。項目は個人比較と同じものが自動で出る |
| `candidates.html` | **PS候補生**（2026-12-27 利用者の指示「候補生用のページを1ページ作り、候補生の毎日の取得もルーティーンに入れる」）。名簿 `data/candidates.csv` は PS候補生のチャット（`Claude outputs/共有_PS候補生/`）が作り、こちらが写す。取得は `scripts/scrape_candidates.py`、記録は `data/candidates_history.csv`。選手一覧のページから入る |
| `candidate.html` | **候補生の詳細**（2026-12-27 利用者の指示）。`?name=` で1人を出す。X・YouTube の推移のグラフ、YouTube の配信と動画のすべて（初回はさかのぼって全部取る。2026-12-27 利用者「配信の記録とかも初回は全部取れよ」）、ランクマッチの記録。元データは `candidates/<id>.json`（`build_candidates`）。一覧のページは男性・女性・VTuber の表に分けて出す（VTuber は group で分け、性別は見ない。2026-12-27 利用者「VTuberカテゴリでいい」） |
| `common.js` | データ読み込み・集計・順位付けの共通処理。**まずここを読む**。`loadData()` は `timeseries.json` を読む（無ければ history.csv）。空・読み込み中・エラーの表示は `stateHTML()` / `loadErrorHTML()` に統一 |
| `style.css` | 全ページ共通。末尾に `@media (max-width: 768px)` が1ブロックだけある |

---

## 4. ドメイン知識（間違えやすいところ）

### 順位表の数字の意味

- **WIN / LOSE** = その節の **ROUND（対戦カード）** 単位の勝敗であって、個人戦の勝敗ではない
- **DIFF** = Σ(自チームのバトル勝数 − 相手チームのバトル勝数)
- **BATTLE POINT** = Σ(自チームのバトル勝数)
- **ソート優先順位は `ROUND WIN → DIFF → BATTLE POINT`**。公式もこの順。
  一度 BATTLE POINT を最優先にして公式と食い違った事故がある。

`result.json` は公式サイトの ROUND スコアから完全に再現できることを検証済み（全ラウンドで一致）。
外部ツールの JSON をコピーする方式は廃止済み。

### 節・半分・ラウンド

- 1シーズン = 14節。各節に「前半戦 / 後半戦」がある
- CSV のマージキー:
  - `battle_details.csv` → `(section, half, round_no, battle_no)`
  - `match_results.csv` → `(section, half, round_no, battle_no, player_name)`
- キーが不足していると**上書きされずに行が増殖する**。実際にこれで153行のゴミが混入した。
- **1日開催の節（3節・6節・10節・12節・14節）は表記が食い違う**: `schedule.csv` は half 空・round_no 1〜4、
  `battle_details.csv` は 前半戦/後半戦・round_no 1〜2。ROUND を突き合わせるときは half/round_no ではなく
  **節 + 対戦カード（2チームの組み合わせ）**で引く（1節で同じ組み合わせは1回だけ）。
- **2回戦総当たりなので、同じ対戦カード・同じ選手の組み合わせは2回出てくる**（第1節と第8節など）。
  試合を引くときは必ず節（section）も一致させる。

### チームタグと表記ゆれ

`CR / ZETA / DFM / VRL / MRG / RC / RDL / LVH`

svlabo 側は略称が違うことがあるので `TEAM_TAG_ALIASES` で吸収している（`VL→VRL`, `RID→RDL`）。
選手名の表記ゆれは `NAME_ALIASES`（common.js。別名は配列で、本人名も常に対象。Chappy と ぱんさく は期間によって svlabo 上の表記が変わる）。

### チームバトルの担当

チームバトル（BATTLE4・5）のクラスは、個人戦で使わなかったクラスから選ぶ。各クラスは個人戦の選手のだれか1人が持ち込んだもの（class_pool）なので、
**チームバトルで使ったクラスを持ち込んだ選手が「担当」**（Shadowverse Vision と同じ考え方）。新しい取得は要らない。`team-stats.js` 参照。

### クラス番号（svlabo の `battle_info`）

`1=エルフ 2=ロイヤル 3=ウィッチ 4=ドラゴン 5=ナイトメア 6=ビショップ 7=ネメシス`

### svlabo 記事の「まだ試合をやっていない」判定

svlabo は**翌日以降の対戦カードを結果が空のまま先に公開する**。取り込んではいけない。
判定は `scrape_svlabo_battle_details.py` の中:

```python
def battle_is_played(b):
    if b.get("winlose") not in ("WIN", "LOSE"): return False
    return str(b.get("use1")) != "0" and str(b.get("use2")) != "0"
```

さらに `article_is_complete()` で「全バトルが実施済み」かつ「各ラウンドに
チームバトル行（pro1/pro2が空）が1つ以上ある」ことを確認している
（ユーザー談: 「チームバトルは必ず1戦以上行われるからそこを判定基準にしてもいい」）。

---

## 5. 過去の事故と対策（再発防止リスト）

| 事故 | 原因 | 対策（実施済み） |
|---|---|---|
| `.git/index.lock` を残してユーザーの pull を破壊 | AI が git を実行した | 2026-12-24 まで git 禁止。今は実行前に確かめ、削除の許可（ロックファイルを消すため）を確かめてから使う（1-1） |
| 実データを複数回消した | リポジトリを空にしてから入れ替えた | 一括上書き禁止（1-7） |
| 公式リニューアルで 153行のゴミ混入（`round=match_14`, `player_name=ネメシス`, `class=LOSE`） | トークン順序変更 + マージキー不足 | セレクタを構造ベースに書き換え、マージキー拡張、`validate()` 追加、CSV を全件再生成 |
| 順位が bogus（0-1 が rank 17、0-2 が rank 23） | ソートキーと順位キーが別物だった。勝率は wins=0 のとき常に0 | **ソートと順位に同一の `rankKey` を使う**。`assignCompetitionRanks(list, keyFn)` は入力が keyFn と同じ順に並んでいることが前提 |
| 通算成績が負け数を無視 | 勝数だけで比較していた | `sortValue: r => r.stats.wins * 100000 - r.stats.losses` |
| ハンバーガーメニューが PC でも畳まれた | `<details>` を使った | 非表示 checkbox + label 方式に変更。**`<details>` は使わない** |
| タップ領域が 34x28 で小さすぎ | — | negative margin で 44x44 に（見た目のバーは不変） |
| index.html の `<title>` が「選手一覧」で players.html と重複 | — | 「順位表」に修正済み |
| 手動編集した result.json が自動処理に上書きされた | 自動取得が走る | 現在は公式から集計する方式なので手動編集は不要 |
| ランクマッチの自動取得が 11-04〜11-16 毎日失敗していたのに気付かなかった | 模擬データだけで確かめ、実ファイル（BOM付きUTF-16、変数名 tmpRanks）で確かめていなかった。`continue-on-error` のため Actions は成功表示 | 文字コード判定と変数名を修正（11-17）。**スクレイパは実ファイルで確かめる。Actions は成功表示でもステップのログと注釈（Annotations）を見る** |
| チーム戦績で「svlabo のデータが無い」と誤表示（1日開催の節） | half/round_no で突き合わせていた | 節 + 対戦カードで突き合わせ（11-17） |
| 通算成績の第8節以降に第1〜4節の使用クラス・配信リンクを表示（65試合） | `findBattleDetail()` が節を見ていなかった | 節も一致させる（11-17） |
| Chappy・ぱんさくの第8弾以降の BEYOND回数・最高順位が数えられていなかった | `NAME_ALIASES` が別名1つだけで本人名を見ていなかった | 別名を配列にし本人名も対象に（11-17） |
| Pages のデプロイが「No artifacts named "github-pages"」で失敗（2026-12-10・12-11 に3回。公開サイトが12-10の内容のまま止まった） | アップロード直後の成果物を同じジョブで探すと、一覧への反映が間に合わないことがある（actions/deploy-pages#451）。同じ実行を Re-run すると成果物が2つになり必ず失敗する | daily-update.yml・deploy-pages.yml ともデプロイを別ジョブに分けた（12-12）。失敗したら deploy ジョブだけ Re-run |
| ランクマッチの自動取得が 11-25〜12-21 毎日失敗していた（新しい期間が入っていなかった） | データファイル名が `rank_261126_1.js` と枝番付きになり、正規表現に合わなかった。`continue-on-error` で Actions は成功表示 | 枝番を受け付けるよう修正（12-22）。**点検では Annotations の「Process completed with exit code 1」の件数と、各データファイルの最終更新日を見る** |
| 12-01・12-09 の日次の記録が抜けた | GitHub のスケジュール実行が6〜20時間遅れ、12:17 JST 予定の実行が翌日（日本時間）にずれた | 1日3回起動し、その日の更新が済んでいなければ取得する（12-22） |
| 同接の記録率（coverage）が0.13前後と低く出ていた（12-09〜12-11） | Shadowverse Vision の更新間隔（約15分15秒）が、空白とみなす長さ（15分）をわずかに超えていた | `poll_live.py` の `GAP_LIMIT` を20分に。`merge_live_sessions.py` が取り込むたびに計算し直す（12-12） |

### 環境上のハマりどころ

- **Playwright のブラウザバイナリは AI のサンドボックスでは落とせない**。実際のスクレイプ検証は
  GitHub Actions のログを落としてもらい、その生テキストに対してパーサを書く方式で行う
- **Chrome のバックグラウンドタブはタイマーが絞られる**（`document.hidden`）。クリックループが壊れる
- `javascript_tool` の出力は **約1150文字で切られる**。大きな抽出は分割する
- `common.js` の `parseCSV()` は `\r` を除去している。自前でテストする際は同じ処理を入れないと誤検知する

---

## 6. データ補正の運用ルール

`history.csv` の数値は外部サイトの表示値をそのまま取っているため、たまに連続性から外れる値が入る。
特に **YouTube 登録者数は上3桁に丸められている**（1.35万人など）ため、丸め由来の揺れと本当の異常の区別が必要。
2026-10-29 に API キーを設定したが、YouTube Data API が返す値も上3桁に丸められている（YouTube 側の仕様）ので、
この問題はキーでは解消しない。

> ユーザー談: 「APIはめんどいからやらない。今までので十分できている」

### 実施済みの補正

| 日付 | 内容 |
|---|---|
| 2026-12-24 | monakawan の 9/16 の `youtube_subscribers` を 479 から前日の 468 に（`468 → 479 → 469` の V字。利用者の指示）。バックアップは `/tmp/history_backup_20261224.csv`（このパソコンの作業用の環境） |
| 2026-09-20 | `youtube_subscribers` 全36件を 9/19 の値に置換（21件が実変更）。ユーザー指示「9/20のみ全データを修正。値は9/19と同じとする」 |
| 2026-09-17 | 「9/16と9/18の**両方**から外れている行」だけを 9/16 の値に戻す（8件）。9/17 は正常に伸びている行が混在していたため一律置換はしていない |

### 補正のやり方（次回もこの手順で）

1. バックアップを取る（`/tmp/history_backup_YYYYMMDD.csv`）
2. **V字/逆V字（前後両日の外側にある値）だけ**を対象にする。単調に増えている値は触らない
3. 前日の値で置き換える。ただし**前日自体が異常な場合は対象から外す**
   （例: monakawan の 9/17 は `468→479→469→483` で、外れているのは 9/16 の 479 のほう）
4. 行単位の置換で行い、**CRLF を維持**する
5. 検算: 総行数・列数・CRLF 数・置換後の推移・全期間の残存異常を出力する
6. `data/snapshots/*.json` は生ログなので**書き換えない**（証跡として残す）

### 触ってはいけないもの

- **`followers`**: 2026-10-27 までの取得元（shadowverse-reference.com）は週1回（水曜）更新で、
  1週間ずつ全員が同じ値の並びになっている。さらに 10/9〜10/27 は取得元の更新停止で 10/8 と同じ値。
  「前日と同じ」補正をかけると正常な値を潰すので触らない。10/28 からは scrape_x.py（FxTwitter API）で毎日の実数
- 期間集計系（`stream_duration` / `watch_time` / `video_view_count` / `video_upload_count`）

### 現在残っている既知の異常

- 2026-09-08 かなで `582 → 588 → 587`（1.0%、丸め由来の可能性）
- 2026-09-18 Hirobosu `1680 → 1700 → 1690`（誤差10、丸め由来）

---

## 7. 変更時の検証チェックリスト

**何かを変えたら、報告する前に必ず確認する。** ユーザーの要求:

> 「まずは細心にできているかどうかを確認しろ」

### データを触ったとき

- [ ] 総行数・列数が想定どおりか
- [ ] CRLF が維持されているか（LF単独が混ざっていないか）
- [ ] 対象行だけが変わっているか（想定外の行が変わっていないか）
- [ ] 変更後の値の推移を目視で出す
- [ ] バックアップを残したか

### サイトを触ったとき

- [ ] 公開サイトの**全8ページ**を開いて崩れていないか
- [ ] スマホ（375px）で `scrollWidth == clientWidth == 375` になっているか（横スクロールが出ていないか）
- [ ] PC 表示が**一切変わっていない**か
- [ ] 新しいページや機能を足したら、`site/index.html` の `CHANGELOG` の先頭に1件足したか（細かい修正や不具合の修正は載せない）
- [ ] ページ間のリンクが全部生きているか（特に選手名 → `player.html?name=`）

### スクレイパを触ったとき

- [ ] 検算に失敗したら**既存ファイルを維持して終了**する作りになっているか
  （`scrape_result.py` は「試合が0件」「未知のチーム名」「DIFFの合計が0でない」「WIN/LOSE合計の不一致」で中断する）
- [ ] Svelte のハッシュ付きクラス名を使っていないか

---

## 8. 保留・未実装

- Twitch API キーは 2026-12-09 から不要（同接は Shadowverse Vision の `/api/live` で Twitch も取れる）。
  Shadowverse Vision の API は GitHub Actions から読めている（2026-12-12 に確認。live-poll.yml は 12-09 夜から5時間45分ずつ
  途切れずに連鎖している）。切り替えた 12-09 の昼〜夜（BO3リーグ当日）は連鎖が始まる前で、記録が無い。この日の分は手で記録した値を `data/live_sessions_manual/2026-12-09_bo3.json` に入れた（2026-12-24、利用者の判断）。
  `live_sessions_manual` は Actions が触らないフォルダーで、`build_site_data.py`・`build_monthly.py`・`other_streams.py` が live_sessions と合わせて読む（同じ key は記録率の高い方）
- Chappy の Twitch は 2026-11-30 から `twitch_streams.json` の換算値で採点している（`send` が `twitch`）。
  `twitch_streams.json` は自動更新されないが、2026-12-17 から、取り込んだ最後の配信より後は同接の記録（`data/live_sessions`）で
  自動で足す（`other_streams.py`）。11月29日〜12月4日の5本は同接の記録が無いので、入れるには TwitchTracker のHTMLを取り込み直す
- 同接の記録（`data/live_sessions/`）を貢献度に使うのは未実装。Twitch（Chappy と同時配信の選手）と Bilibili（Mishadow51 のライブ）の
  評価に使う予定。データが溜まってから、YouTube の配信で「同接・視聴時間」と「再生数」の関係を求めて換算する
- `scrape_bilibili.py` は Actions からほとんど取れていない（2026-12-12 に確認）。2026-12-17 から、貢献度の Bilibili の投稿動画は
  `vision_channels.json`（Shadowverse Vision）の方が新しければそちらを使うので、止まっていても貢献度は更新される。11-29 に手で入れた25本のうち、その後に再生数が
  更新されたのは4本だけで、12-07 以降は1本も取れず `bilibili_videos.json` が更新されていない（1本も取れない日は書き換えない作り）。
  原因の特定には Actions の「Fetch Bilibili videos」のログが要る（ログの閲覧には GitHub へのログインが必要で、AI からは見られない）

- （済）YouTube Data API キー: 2026-10-29 に配信分析のため設定することになった（GitHub Secrets `YOUTUBE_API_KEY`）。
  Actions から YouTube の視聴ページを読むとボット判定で弾かれるため、配信1本ごとの日時・再生数はキーが前提
- （済）Twitch フォロワー数: API では本人のOAuthが必要で不可だったが、2026-12-17 から Shadowverse Vision のページの値を毎日記録している（`vision_channels.json`）
- 過去データのバックフィル（reference側は4月前半まで遡れる）
- クラス別勝率などの追加集計ページ

---

## 9. README.md の索引

詳細が必要になったら該当節だけ読む（`grep -n '^#' README.md` で行番号が出る）。

| 知りたいこと | README の節 |
|---|---|
| 既存リポジトリ更新時の注意 | 【重要】既存リポジトリを更新するときの注意 |
| セットアップ・APIキー | セットアップ手順 / YouTube Data APIキーの取得方法 |
| 選手名の表記ゆれ | 選手名の表記ゆれについて（NAME_ALIASES） |
| 対戦成績のデータ構造 | 対戦成績について（match_results.csv・battle_details.csv） |
| チーム戦績ページの設計 | チーム戦績について（team.html） |
| 選手一覧の設計 | 選手一覧について（players.html） |
| 比較表の期間セレクタ | 比較の表について（compare.html） |
| 日程・「次の節」の定義 | 日程について（schedule.csv） |
| スマホのナビ | スマホのナビについて |
| 公式リニューアルの影響 | 公式サイトのリニューアルについて（2026-08-27） |
| 各取得元の制約 | 既知の制約・注意点 |
| チーム活動・チーム横断の判定 | チーム活動について（team_activity.py / data/team_activity.json） |
| Twitch・Bilibili の配信の取り込み・換算式 | Twitch・Bilibili の配信の取り込みについて |
| 同接の記録・Twitch APIキー・Bilibili | 配信中の同接の記録について（poll_live.py / live-poll.yml） |
| 順位の計算根拠 | チーム順位について（result.json） |
| history.csv の列定義 | history.csv のスキーマ |
| 配信分析の取得方法・対象外 | 配信分析について（scrape_streams.py / data/streams.json / stream-analysis.js） |
| ページが読む集計ファイル | ページの読み込みの軽量化について（build_site_data.py） |
| ランクマッチの自動取得 | ランクマッチのリーダーボードの自動取得について（scrape_svlabo_ranks.py） |
