#!/usr/bin/env python3
"""undervisited-radar — Variant B entry (gc22).

Ranks Roblox games by their probability of breaking out to 100k visits
in 30 days, using a 19-feature logistic model fitted on the 12 practice
snapshots. Stdlib only, fully deterministic.

I/O: reads one snapshot JSON from /input/<id>.in, writes
{"ranked": [...]} (at most 10 eligible game ids) to /output/<id>.out.
Invocation, in order: argv[1]/argv[2] paths; MAKEFUN_INPUT_DIR /
MAKEFUN_CASE_ID / MAKEFUN_OUTPUT_DIR env; scan /input for *.in files.
"""

import json
import math
import os
import sys

# Variant B — 19 features, in this exact order:
# log(r7+1), log(r3+1), log_slope_rob*10, log_slope*10, slope/(r7+1),
# log(growth+0.01), fav, sess/10, log(age+1), log(spike_ratio+0.01),
# last3_growth, nz/14, flat, log(r7/need+0.01), log(visits+1), wk_drift,
# wk_med_growth, wk_frac_growing, launch.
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
MAX_PICKS = 10


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    if n % 2:
        return float(s[n // 2])
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def ols_slope(ys):
    """OLS slope of ys against t = 0..n-1."""
    n = len(ys)
    if n < 2:
        return 0.0
    tbar = (n - 1) / 2.0
    ybar = mean(ys)
    num = sum((t - tbar) * (y - ybar) for t, y in enumerate(ys))
    den = sum((t - tbar) ** 2 for t in range(n))
    return num / den if den else 0.0


def per_game_features(game):
    """Compute the per-game (non-week) raw features for one game."""
    d = [float(v) for v in game["daily_visits"]]
    n = len(d)
    V = float(game["visits"])
    F = float(game["favorites"])
    S = float(game["avg_session_min"])
    A = float(game["days_since_release"])

    r3 = mean(d[-3:])
    r7 = mean(d[-7:])
    a14 = mean(d)
    last = d[-1]
    mx = max(d)
    med = median(d)

    slope = ols_slope(d)
    log_slope = ols_slope([math.log(v + 1.0) for v in d])

    d_rob = list(d)
    first_max = d.index(mx)
    d_rob[first_max] = float(int(med))
    log_slope_rob = ols_slope([math.log(v + 1.0) for v in d_rob])

    early = mean(d[:7]) if n >= 7 else a14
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
    tail_mean = mean(tail7)
    var = mean([(v - tail_mean) ** 2 for v in tail7])
    flat = math.sqrt(var) / (tail_mean + 1e-9)

    need = (BREAKOUT_TARGET - V) / 30.0
    fav = F / V if V > 0 else 0.0
    launch = 1.0 if (A <= 5 and nz <= 5) else 0.0

    return {
        "r3": r3, "r7": r7, "last": last,
        "log_slope_rob": log_slope_rob, "log_slope": log_slope,
        "slope": slope, "growth": growth, "fav": fav, "sess": S,
        "age": A, "spike_ratio": spike_ratio,
        "last3_growth": last3_growth, "nz": nz, "flat": flat,
        "need": need, "visits": V,
    }


def week_features(games):
    """Snapshot-wide week features: drift, median half-growth, frac growing."""
    nw = min(len(g["daily_visits"]) for g in games)
    tot = [0.0] * nw
    for g in games:
        d = g["daily_visits"]
        for t in range(nw):
            tot[t] += float(d[t])
    wk_drift = (tot[-1] - tot[0]) / max(tot[0], 1.0)

    h = nw // 2
    gws = []
    for g in games:
        d = [float(v) for v in g["daily_visits"]]
        e = mean(d[:h])
        r = mean(d[-h:])
        if e > 0:
            gw = r / e
        elif r > 0:
            gw = 9.9
        else:
            gw = 0.0
        gws.append(gw)
    wk_med_growth = median(gws)
    wk_frac_growing = (sum(1 for gw in gws if gw > 1.2) / len(gws)) if gws else 0.0
    return wk_drift, wk_med_growth, wk_frac_growing


def score_game(feats, wk):
    """Logistic probability of breaking out, from the 19-feature vector."""
    wk_drift, wk_med_growth, wk_frac_growing = wk
    x = [
        math.log(feats["r7"] + 1.0),
        math.log(feats["r3"] + 1.0),
        feats["log_slope_rob"] * 10.0,
        feats["log_slope"] * 10.0,
        feats["slope"] / (feats["r7"] + 1.0),
        math.log(feats["growth"] + 0.01),
        feats["fav"],
        feats["sess"] / 10.0,
        math.log(feats["age"] + 1.0),
        math.log(feats["spike_ratio"] + 0.01),
        feats["last3_growth"],
        feats["nz"] / 14.0,
        feats["flat"],
        math.log(feats["r7"] / feats["need"] + 0.01),
        math.log(feats["visits"] + 1.0),
        wk_drift,
        wk_med_growth,
        wk_frac_growing,
        1.0 if feats["age"] <= 5 and feats["nz"] <= 5 else 0.0,
    ]
    logit = B
    for xi, wi, mui, sdi in zip(x, W, MU, SD):
        logit += ((xi - mui) / sdi) * wi
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    e = math.exp(logit)
    return e / (1.0 + e)


def rank_snapshot(data):
    games = data["games"]
    wk = week_features(games)
    wk_drift, wk_med_growth, _ = wk

    # Rule 1: cold week -> empty.
    if wk_drift < 0.05 and wk_med_growth < 0.95:
        return []

    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX_VISITS:
            continue
        feats = per_game_features(g)
        p = score_game(feats, wk)
        scored.append((g["id"], p))

    # Rule 2: total probability too low -> empty.
    sum_p = sum(p for _, p in scored)
    if sum_p < 0.5:
        return []

    # Rule 3: top-k by P desc, ties by id asc.
    k = int(round(sum_p))
    k = max(1, min(MAX_PICKS, k))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return [gid for gid, _ in scored[:k]]


def process_file(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    ranked = rank_snapshot(data)
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"ranked": ranked}, f)
        f.write("\n")


def main(argv):
    # (a) explicit argv paths.
    if len(argv) >= 3:
        process_file(argv[1], argv[2])
        return 0
    # (b) env vars.
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    case_id = os.environ.get("MAKEFUN_CASE_ID")
    if case_id:
        process_file(os.path.join(in_dir, case_id + ".in"),
                     os.path.join(out_dir, case_id + ".out"))
        return 0
    # (c) scan /input for *.in.
    for name in sorted(os.listdir(in_dir)):
        if name.endswith(".in"):
            case = name[:-3]
            process_file(os.path.join(in_dir, name),
                         os.path.join(out_dir, case + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
