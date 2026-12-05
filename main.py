#!/usr/bin/env python3
"""Undervisited Radar — Variant B (gc22 entry).

Ranks Roblox games under 25,000 visits most likely to break out past
100,000 visits in the next 30 days, from a single snapshot of daily
visits. Pure stdlib, fully deterministic: no randomness, no network,
no timestamps. Reads /input/<id>.in, writes /output/<id>.out.

Model: per-game logistic regression over 19 features (see FEATURES),
standardized with fixed mu/sd, plus two week-level gate features.
This variant drops the two most recency-heavy signals (log(last+1) and
last_r7) and leans harder on the 3-day/7-day momentum and slope terms.
Decision rule: quiet-week gate, then a sum-of-probabilities gate,
then top-k by probability (ties by game id).
"""

import json
import math
import os
import sys

# --- Fitted model (Variant B: 19 features, fixed) -------------------------
WEIGHTS = [
    0.338543, 0.611703, -0.348141, -0.10575, 0.789371, 0.088754, 0.36325,
    0.199603, -0.41335, -0.265804, -0.065013, 0.059288, -0.330775, 0.285776,
    -0.138983, 0.143395, 0.381842, 0.272386, 0.18873,
]
BIAS = -4.524318
MU = [
    4.624823, 4.712229, 0.969832, 1.235262, 0.037264, 1.027543, 0.052467,
    1.389871, 3.651685, 1.594397, 40.056408, 0.852258, 0.473953, -2.955848,
    8.060291, 0.433299, 1.062459, 0.395794, 0.143656,
]
SD = [
    1.50224, 1.546112, 1.764427, 2.043192, 0.084014, 1.732146, 0.029847,
    0.774814, 1.480906, 2.104707, 195.984546, 0.287697, 0.528077, 1.073713,
    1.31499, 0.460345, 0.149187, 0.137174, 0.35074,
]

ELIGIBLE_MAX_VISITS = 25000
BREAKOUT_TARGET = 100000


def avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


def med_of(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    m = n // 2
    if n % 2:
        return float(s[m])
    return (s[m - 1] + s[m]) / 2.0


def pstdev(xs):
    if not xs:
        return 0.0
    m = avg(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def slope_ols(values):
    """OLS slope of `values` against t = 0..n-1."""
    n = len(values)
    if n < 2:
        return 0.0
    tb = (n - 1) / 2.0
    vb = avg(values)
    num = sum((t - tb) * (v - vb) for t, v in enumerate(values))
    den = sum((t - tb) ** 2 for t in range(n))
    return num / den if den else 0.0


def log_slope(d):
    return slope_ols([math.log(v + 1.0) for v in d])


def robust_log_slope(d, peak, med):
    """log_slope after replacing the FIRST peak entry with int(median)."""
    dd = list(d)
    for i, v in enumerate(dd):
        if v == peak:
            dd[i] = int(med)
            break
    return log_slope(dd)


def week_context(games):
    """Week-level context over ALL games in the snapshot."""
    if not games:
        return 0.0, 0.0, 0.0
    nw = min(len(g["daily_visits"]) for g in games)
    tot = [0.0] * nw
    for g in games:
        d = g["daily_visits"]
        for t in range(nw):
            tot[t] += d[t]
    drift = (tot[-1] - tot[0]) / max(tot[0], 1.0)
    h = nw // 2
    gw = []
    for g in games:
        d = g["daily_visits"]
        e = avg(d[:h]) if h else 0.0
        r = avg(d[-h:]) if h else 0.0
        if e > 0:
            gw.append(r / e)
        elif r > 0:
            gw.append(9.9)
        else:
            gw.append(0.0)
    med_growth = med_of(gw)
    frac_growing = sum(1 for x in gw if x > 1.2) / len(gw) if gw else 0.0
    return drift, med_growth, frac_growing


def features_of(g, drift, med_growth, frac_growing):
    """The 19 Variant B features, in model order."""
    d = [float(v) for v in g["daily_visits"]]
    n = len(d)
    visits = float(g["visits"])
    favs = float(g["favorites"])
    sess = float(g["avg_session_min"])
    age = float(g["days_since_release"])

    r3 = avg(d[-3:])
    r7 = avg(d[-7:])
    peak = max(d)
    med = med_of(d)
    slope = slope_ols(d)
    ls = log_slope(d)
    lsr = robust_log_slope(d, peak, med)
    early = avg(d[:7]) if n >= 7 else avg(d)
    if early > 0:
        growth = r7 / early
    elif r7 > 0:
        growth = 99.0
    else:
        growth = 0.0
    spike = peak / (med + 1.0)
    nz = sum(1 for v in d if v > 0)
    last3 = avg(d[-3:])
    prev3 = avg(d[-6:-3])
    last3_growth = last3 / (prev3 + 1.0)
    tail = d[-7:]
    flat = pstdev(tail) / (avg(tail) + 1e-9)
    need = (BREAKOUT_TARGET - visits) / 30.0
    need = max(need, 1e-9)
    fav = favs / visits if visits > 0 else 0.0
    launch = 1.0 if (age <= 5 and nz <= 5) else 0.0

    return [
        math.log(r7 + 1.0),
        math.log(r3 + 1.0),
        lsr * 10.0,
        ls * 10.0,
        slope / (r7 + 1.0),
        math.log(growth + 0.01),
        fav,
        sess / 10.0,
        math.log(age + 1.0),
        math.log(spike + 0.01),
        last3_growth,
        nz / 14.0,
        flat,
        math.log(r7 / need + 0.01),
        math.log(visits + 1.0),
        drift,
        med_growth,
        frac_growing,
        launch,
    ]


def prob_of(feats):
    logit = BIAS
    for x, w, mu, sd in zip(feats, WEIGHTS, MU, SD):
        logit += ((x - mu) / sd) * w
    if logit >= 0:
        return 1.0 / (1.0 + math.exp(-logit))
    e = math.exp(logit)
    return e / (1.0 + e)


def rank(data):
    games = data.get("games", [])
    drift, med_growth, frac_growing = week_context(games)

    # Gate 1: quiet week — nothing is expected to break out.
    if drift < 0.05 and med_growth < 0.95:
        return []

    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX_VISITS:
            continue
        scored.append(
            (prob_of(features_of(g, drift, med_growth, frac_growing)), g["id"])
        )

    # Gate 2: total expected breakouts too low to name any.
    total = sum(p for p, _ in scored)
    if total < 0.5:
        return []

    # k = round(sum of P) clipped to [1, 10]: the expected number of
    # breakouts in the snapshot is also the size of the shortlist.
    k = int(round(total))
    k = max(1, min(10, k))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:k]]


def run_case(in_path, out_path):
    with open(in_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    answer = {"ranked": rank(data)}
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(answer, fh, separators=(",", ":"))
        fh.write("\n")


def main(argv):
    # (a) explicit argv paths: main.py <input> [ <output> ]
    if len(argv) >= 2:
        in_path = argv[1]
        if len(argv) >= 3:
            out_path = argv[2]
        else:
            base = os.path.basename(in_path)
            stem = base[:-3] if base.endswith(".in") else base
            out_path = os.path.join(
                os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                stem + ".out",
            )
        run_case(in_path, out_path)
        return 0

    # (b) env-driven single case
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR")
    case = os.environ.get("MAKEFUN_CASE_ID")
    if in_dir and case:
        run_case(
            os.path.join(in_dir, case + ".in"),
            os.path.join(
                os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                case + ".out",
            ),
        )
        return 0

    # (c) scan /input (or MAKEFUN_INPUT_DIR) for *.in, write each to
    #     MAKEFUN_OUTPUT_DIR (default /output).
    scan = in_dir or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(n for n in os.listdir(scan) if n.endswith(".in"))
    if names:
        for name in names:
            run_case(
                os.path.join(scan, name),
                os.path.join(out_dir, name[:-3] + ".out"),
            )
        return 0

    # (d) piped stdin fallback: one snapshot on stdin, answer on stdout.
    if not sys.stdin.isatty():
        raw = sys.stdin.read()
        if raw.strip():
            data = json.loads(raw)
            json.dump(
                {"ranked": rank(data)}, sys.stdout, separators=(",", ":")
            )
            sys.stdout.write("\n")
            return 0

    sys.stderr.write("no input found\n")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
