"""PS予想企画: オッズを作ったときの各チームの支持率を3連単のオッズから割り出し、全券種のオッズで確かめる。

企画のオッズの作り方（このスクリプトで、公開された556個の数字がすべて一致することを確かめた）:
  支持率 p（%、小数1位）を合計で割り、1〜3着の確率はハービルの式で出す。
    1着 a・2着 b・3着 c の確率 = p_a × p_b/(1-p_a) × p_c/(1-p_a-p_b)
  単勝・2連単・2連複・3連複・3連単 = (1 - 控除率) ÷ 確率
  複勝 = 1 + ((1 - 控除率) - 的中3チームの p の合計) ÷ (3 × 自分の p)
  ワイド = 1 + ((1 - 控除率) - 的中3組の2連複の確率の合計) ÷ (3 × 自分の組の2連複の確率)
  いずれも0.1倍未満切り捨て。複勝・ワイドの幅は、一緒に入る相手の組み合わせ全部での最小と最大。
  控除率: 単勝20%、複勝20%、ワイド23%、2連複23%、2連単25%、3連複28%、3連単30%

使い方: python scripts/fit_yoso_support.py   （numpy と scipy が必要）
結果は site/yoso/odds.json の support に書く。
"""
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

PATH = Path(__file__).resolve().parent.parent / "site" / "yoso" / "odds.json"
T = list(range(1, 9))
TAKEOUT = {"win": 0.20, "place": 0.20, "wide": 0.23, "quinella": 0.23, "exacta": 0.25, "trio": 0.28, "trifecta": 0.30}


def floor1(x):
    return math.floor(x * 10) / 10  # サイトの JavaScript（Math.floor(x * 10) / 10）と同じ計算


def harville(p, seq):
    pr, used = 1.0, 0.0
    for a in seq:
        pr *= p[a] / (1 - used)
        used += p[a]
    return pr


def probabilities(p):
    return {
        "win": {str(i): p[i] for i in T},
        "exacta": {f"{a}-{b}": harville(p, [a, b]) for a, b in itertools.permutations(T, 2)},
        "quinella": {f"{a}-{b}": harville(p, [a, b]) + harville(p, [b, a]) for a, b in itertools.combinations(T, 2)},
        "trifecta": {f"{a}-{b}-{c}": harville(p, [a, b, c]) for a, b, c in itertools.permutations(T, 3)},
        "trio": {f"{a}-{b}-{c}": sum(harville(p, s) for s in itertools.permutations([a, b, c]))
                 for a, b, c in itertools.combinations(T, 3)},
    }


def pool_odds(share, hit_keys, mine, t):
    return floor1(1 + ((1 - t) - sum(share[k] for k in hit_keys)) / (3 * share[mine]))


def key(*a):
    return "-".join(map(str, sorted(a)))


def verify(odds, rates):
    # 足し算もサイトの JavaScript と同じ順で1つずつ行う（Python 3.12 以降の sum は誤差を補正するため、結果が少し変わる）
    tot = 0.0
    for i in T:
        tot += rates[i]
    p = {i: rates[i] / tot for i in T}
    bad, n = [], 0
    for kind, pr in probabilities(p).items():
        for k, v in pr.items():
            n += 1
            got = floor1((1 - TAKEOUT[kind]) / v)
            if got != float(odds[kind][k]):
                bad.append((kind, k, got, odds[kind][k]))
    q = probabilities(p)["quinella"]
    for i in T:
        vals = [pool_odds({str(x): p[x] for x in T}, [str(i), str(j), str(l)], str(i), TAKEOUT["place"])
                for j, l in itertools.combinations([x for x in T if x != i], 2)]
        n += 2
        want = [float(x) for x in odds["place"][str(i)].split(" - ")]
        if [min(vals), max(vals)] != want:
            bad.append(("place", str(i), [min(vals), max(vals)], want))
    for a, b in itertools.combinations(T, 2):
        vals = [pool_odds(q, [key(a, b), key(a, c), key(b, c)], key(a, b), TAKEOUT["wide"]) for c in T if c not in (a, b)]
        n += 2
        want = [float(x) for x in odds["wide"][key(a, b)].split(" - ")]
        if [min(vals), max(vals)] != want:
            bad.append(("wide", key(a, b), [min(vals), max(vals)], want))
    return n, bad


def main():
    odds = json.loads(PATH.read_text(encoding="utf-8"))
    tri = {tuple(map(int, k.split("-"))): float(v) for k, v in odds["trifecta"].items()}

    def resid(x):
        v = np.abs(x)
        p = dict(zip(T, v / v.sum()))
        return [math.log((1 - TAKEOUT["trifecta"]) / harville(p, k)) - math.log(o) for k, o in tri.items()]

    x0 = np.array([1 / float(odds["win"][str(i)]) for i in T])
    v = np.abs(least_squares(resid, x0).x)
    p = v / v.sum()
    # 支持率は小数1位で決めてあるので、一番大きいチームを基準に%へ直して丸める。合計が100にならないことがある
    best = None
    for top in np.arange(20.0, 40.0, 0.1):
        rates = {i: round(float(p[i - 1] / p.max() * top), 1) for i in T}
        n, bad = verify(odds, rates)
        if best is None or len(bad) < len(best[2]):
            best = (rates, n, bad)
        if not bad:
            break
    rates, n, bad = best
    print("支持率(%)", rates, "合計", round(sum(rates.values()), 1))
    print(f"確かめた数字 {n} 個、合わないもの {len(bad)} 個", bad[:10])
    odds["support"] = {
        "note": "オッズを作ったときの支持率（%、小数1位）。3連単のオッズから逆算し、全券種の数字がこの値で再現できることを "
                "scripts/fit_yoso_support.py で確かめた。使うときは合計で割る。",
        "rates": {str(i): rates[i] for i in T},
        "takeout": TAKEOUT,
    }
    PATH.write_text(json.dumps(odds, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
