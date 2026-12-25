"""貢献度の合計点と順位を、日ごとに data/contribution_history.csv に記録する（2026-12-23〜）。

貢献度は毎日作り直しているが、過去の点数が残っていなかったため、順位の推移を見られるように記録する。
daily-update.yml のデータ取得の最後（コミットの前）に実行する。同じ日にもう一度実行したら、その日の行を書き直す。
計算はサイトと同じ式で行う（build_contribution.py で contribution.json を作り、contribution_totals.js で合計する）。
node が無い環境では何もせずに終わる。

列: date（日本時間）, player_name, team, total, rank, comp（PS）, send（配信）, lad（ランクマッチ。2026-12-24 から全ビヨンドを含む）, team_act（主催を含む。チーム活動）,
    cross（チーム横断）, bonus（大会加点・WGP予選・世界大会）, other（note・表彰・手入力の補正。2026-12-24 から国内活動を含む）
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile

from build_contribution import write
from common import DATA_DIR, today_str

OUT = os.path.join(DATA_DIR, "contribution_history.csv")
COLS = ["date", "player_name", "team", "total", "rank", "comp", "send", "lad", "team_act", "cross", "bonus", "other"]


def main():
    if not shutil.which("node"):
        print("[contribution_history] node が無いので記録しない", file=sys.stderr)
        return 0
    date = today_str()
    with tempfile.TemporaryDirectory() as tmp:
        write(tmp)
        res = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "contribution_totals.js"),
                              os.path.join(tmp, "contribution.json")], capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        print(res.stderr, file=sys.stderr)
        return 1
    rows = json.loads(res.stdout)
    old = []
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8", newline="") as f:
            old = [r for r in csv.DictReader(f) if r["date"] != date]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        for r in old:
            w.writerow(r)
        for r in rows:
            w.writerow({"date": date, "player_name": r["player"], **{k: r[k] for k in COLS[2:] if k != "player_name"}})
    print(f"[contribution_history] {date} {len(rows)}人を記録")
    return 0


if __name__ == "__main__":
    sys.exit(main())
