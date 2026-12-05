#!/usr/bin/env python3
"""undervisited-radar — Variant B (gc22 entry).

19-feature logistic ranker. Predicts which undervisited games
(visits < 25000) are most likely to break out to 100k visits in 30 days,
and ranks the top-k by breakout probability.

Written from ALGORITHM_SPEC.md only. Python 3.13, stdlib only,
fully deterministic: no randomness, no network, no timestamps.
"""

import json
import math
import os
import sys

# ---------------------------------------------------------------------------
# Variant B fitted parameters (fixed — do not retune)
# Feature order:
#   log(r7+1), log(r3+1), log_slope_rob*10, log_slope*10, slope/(r7+1),
#   log(growth+0.01), fav, sess/10, log(age+1), log(spike_ratio+0.01),
#   last3_growth, nz/14, flat, log(r7/need+0.01), log(visits+1),
#   wk_drift, wk_med_growth, wk_frac_growing, launch
# ---------------------------------------------------------------------------

W = [0.338543, 0.611703, -0.348141, -0.10575, 0.789371, 0.088754, 0.36325,
     0.199603, -0.41335, -0.265804, -0.065013, 0.059288, -0.330775, 0.285776,
     -0.138983, 0.143395, 0.381842, 0.272386, 0.18873]
B = -4.524318
MU = [4.624823, 4.712229, 0.969832, 1.235262, 0.037264, 1.027543, 0.052467,
      1.389871, 3.651685, 1.594397, 40.056408, 0.852258, 0.473953, -2.955848,
      8.060291, 0.433299, 1.062459, 0.395794, 0.143656]
SD = [1.50224, 1.546112, 1.764427, 2.043192, 0.084014, 1.732146, 0.029847,
      0.774814, 1.480906, 2.104707, 195.984546, 0.287697, 0.528077, 1.073713,
      1.31499, 0.460345, 0.149187, 0.137174, 0.35074]

ELIGIBLE_MAX_VISITS = 25000
BREAKOUT_TARGET = 100000


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2 == 1:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def ols_slope(ys):
    """OLS slope of ys against t = 0..n-1."""
    n = len(ys)
    if n < 2:
        return 0.0
    tbar = (n - 1) / 2.0
    ybar = sum(ys) / n
    num = 0.0
    den = 0.0
    for t, y in enumerate(ys):
        dt = t - tbar
        num += dt * (y - ybar)
        den += dt * dt
    return num / den if den != 0.0 else 0.0


def week_features(games):
    """Snapshot-wide week features: (wk_drift, wk_med_growth, wk_frac_growing)."""
    if not games:
        return 0.0, 0.0, 0.0
    nw = min(len(g["daily_visits"]) for g in games)
    if nw == 0:
        return 0.0, 0.0, 0.0
    tot = [0] * nw
    for g in games:
        d = g["daily_visits"]
        for t in range(nw):
            tot[t] += d[t]
    wk_drift = (tot[-1] - tot[0]) / max(tot[0], 1)
    h = nw // 2
    grows = []
    for g in games:
        d = g["daily_visits"]
        e = mean(d[:h]) if h > 0 else 0.0
        r = mean(d[-h:]) if h > 0 else 0.0
        if e > 0:
            gw = r / e
        elif r > 0:
            gw = 9.9
        else:
            gw = 0.0
        grows.append(gw)
    wk_med_growth = median(grows)
    wk_frac_growing = (
        sum(1 for gw in grows if gw > 1.2) / len(grows) if grows else 0.0
    )
    return wk_drift, wk_med_growth, wk_frac_growing


def game_features(g, wk):
    """Return the 19 Variant B features for one game, in order."""
    d = [float(v) for v in g["daily_visits"]]
    n = len(d)
    visits = float(g["visits"])
    favs = float(g["favorites"])
    sess = float(g["avg_session_min"])
    age = float(g["days_since_release"])

    r3 = mean(d[-3:])
    r7 = mean(d[-7:])
    last = d[-1] if n else 0.0
    mx = max(d) if n else 0.0
    med = median(d)

    slope = ols_slope(d)
    log_d = [math.log(v + 1.0) for v in d]
    log_slope = ols_slope(log_d)

    # Robust log slope: replace the FIRST max entry with int(median).
    d_rob = list(d)
    if n:
        idx = d.index(mx)
        d_rob[idx] = float(int(med))
    log_slope_rob = ols_slope([math.log(v + 1.0) for v in d_rob])

    early = mean(d[:7]) if n >= 7 else mean(d)
    if early > 0:
        growth = r7 / early
    elif r7 > 0:
        growth = 99.0
    else:
        growth = 0.0

    spike_ratio = mx / (med + 1.0)
    nz = sum(1 for v in d if v > 0)

    last3 = mean(d[-3:])
    prev3 = mean(d[-6:-3])
    last3_growth = last3 / (prev3 + 1.0)

    tail7 = d[-7:]
    m7 = mean(tail7)
    var7 = sum((v - m7) ** 2 for v in tail7) / len(tail7) if tail7 else 0.0
    flat = math.sqrt(var7) / (m7 + 1e-9)

    need = (BREAKOUT_TARGET - visits) / 30.0
    fav = favs / visits if visits > 0 else 0.0
    launch = 1.0 if (age <= 5 and nz <= 5) else 0.0

    wk_drift, wk_med_growth, wk_frac_growing = wk

    return [
        math.log(r7 + 1.0),
        math.log(r3 + 1.0),
        log_slope_rob * 10.0,
        log_slope * 10.0,
        slope / (r7 + 1.0),
        math.log(growth + 0.01),
        fav,
        sess / 10.0,
        math.log(age + 1.0),
        math.log(spike_ratio + 0.01),
        last3_growth,
        nz / 14.0,
        flat,
        math.log(r7 / need + 0.01) if need != 0.0 else math.log(0.01),
        math.log(visits + 1.0),
        wk_drift,
        wk_med_growth,
        wk_frac_growing,
        launch,
    ]


def breakout_prob(feats):
    logit = B
    for x, w, mu, sd in zip(feats, W, MU, SD):
        logit += ((x - mu) / sd) * w
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    e = math.exp(logit)
    return e / (1.0 + e)


def rank_snapshot(data):
    """Apply the decision rule; return {"ranked": [...]}."""
    games = data.get("games", [])
    wk = week_features(games)
    wk_drift, wk_med_growth, _ = wk

    # Rule 1: cold snapshot -> empty.
    if wk_drift < 0.05 and wk_med_growth < 0.95:
        return {"ranked": []}

    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX_VISITS:
            continue
        feats = game_features(g, wk)
        scored.append((breakout_prob(feats), g["id"]))

    # Rule 2: total probability mass too low -> empty.
    sum_p = sum(p for p, _ in scored)
    if sum_p < 0.5:
        return {"ranked": []}

    # Rule 3: k = round(sumP) clipped to [1, 10]; top-k by P desc, id asc.
    k = int(round(sum_p))
    k = max(1, min(10, k))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return {"ranked": [gid for _, gid in scored[:k]]}


def process_file(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    answer = rank_snapshot(data)
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(answer, f)
        f.write("\n")


def main(argv):
    # (a) argv[1] = input path, argv[2] = output path.
    if len(argv) >= 3:
        process_file(argv[1], argv[2])
        return 0
    if len(argv) == 2:
        in_path = argv[1]
        out_path = os.path.join(
            os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
            os.path.basename(in_path).replace(".in", ".out"),
        )
        process_file(in_path, out_path)
        return 0

    # (b) env-driven single case.
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    case_id = os.environ.get("MAKEFUN_CASE_ID")
    if case_id:
        process_file(
            os.path.join(input_dir, case_id + ".in"),
            os.path.join(output_dir, case_id + ".out"),
        )
        return 0

    # (c) scan /input for *.in and process each.
    for name in sorted(os.listdir(input_dir)):
        if name.endswith(".in"):
            process_file(
                os.path.join(input_dir, name),
                os.path.join(output_dir, name[:-3] + ".out"),
            )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
