"""poll_live.py が記録した「終わった配信」を data/live_sessions/YYYY-MM.json に取り込む。

daily-update.yml から呼ぶ。poll_live.py はコミットを増やさないため結果を Actions のキャッシュ
（live_state/sessions.json、直近14日分）にだけ書いている。ここでそれを読み、配信の開始日（日本時間）の
月ごとのファイルに、配信ごとのキー（key）でまとめる。同じキーは新しい方で上書きするが、
既存の行の方が記録率（coverage）が高い場合は既存の行を残す。既存の行は消さない。
月ごとに分けているのは、毎日のコミットで書き換わるファイルを小さく保つため。

使い方: python merge_live_sessions.py [live_state/sessions.json のパス]
"""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from common import DATA_DIR
from poll_live import summarize

REPO_ROOT = os.path.dirname(DATA_DIR)
OUT_DIR = os.path.join(DATA_DIR, "live_sessions")
JST = timezone(timedelta(hours=9))


def month_of(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m")


def resummarize(s):
    """Shadowverse Vision から記録した配信（2026-12-09〜）は、平均同接・記録率を poll_live.summarize() の今の式で
    計算し直す。2026-12-12 に空白とみなす長さ（GAP_LIMIT）を直す前に記録した分も、ここで正しい値になる。"""
    if s.get("source") == "shadowverse-vision" and s.get("samples") and s.get("duration_sec"):
        summarize(s)
    return s


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_ROOT, "live_state", "sessions.json")
    try:
        with open(src, encoding="utf-8") as f:
            incoming = json.load(f).get("sessions", [])
    except (OSError, ValueError) as e:
        print(f"[live-merge] {src} を読めないため何もしない: {e}")
        return 0
    by_month = defaultdict(list)
    for s in incoming:
        by_month[month_of(s["started_at"])].append(s)
    os.makedirs(OUT_DIR, exist_ok=True)
    for month, rows in sorted(by_month.items()):
        path = os.path.join(OUT_DIR, f"{month}.json")
        try:
            with open(path, encoding="utf-8") as f:
                current = json.load(f).get("sessions", [])
        except (OSError, ValueError):
            current = []
        before = {s["key"]: json.loads(json.dumps(s)) for s in current}
        merged = {s["key"]: resummarize(s) for s in current}
        for s in rows:
            s = resummarize(s)
            old = merged.get(s["key"])
            if old and (old.get("coverage") or 0) > (s.get("coverage") or 0):
                continue
            merged[s["key"]] = s
        if merged == before:
            print(f"[live-merge] {month}: 変更なし")
            continue
        out = sorted(merged.values(), key=lambda s: (s["started_at"], s["key"]))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"month": month, "sessions": out}, f, ensure_ascii=False, separators=(",", ":"))
        print(f"[live-merge] {month}: {len(merged) - len(before)}件追加（計算し直した行を含めて書き換え）、合計{len(out)}件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
