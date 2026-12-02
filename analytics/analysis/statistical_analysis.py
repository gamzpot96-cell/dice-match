import math

import numpy as np
import pandas as pd
from scipy.stats import binomtest, chisquare, fisher_exact

from validate_data import LEVELS, combinations

ALPHA = .05
BOOT_SEED = 2403
BOOT_REPEATS = 1000


def rate(wins, n):
    wins, n = int(wins), int(n)
    if not n:
        return {"wins": wins, "n": n, "rate": None, "ci": [None, None]}
    ci = binomtest(wins, n).proportion_ci(.95, method="wilson")
    return {"wins": wins, "n": n, "rate": wins / n, "ci": [ci.low, ci.high]}


def comparison(a, b, draws):
    a, b, draws = map(int, (a, b, draws))
    n = a + b + draws
    return {"n": n, "draws": draws, "a_all": rate(a, n), "b_all": rate(b, n),
            "a_decisive": rate(a, a + b), "b_decisive": rate(b, a + b),
            "gap_all": (a - b) / n if n else None,
            "p": float(binomtest(a, a + b, .5).pvalue) if a + b else None}


def holm(rows):
    valid = sorted((r for r in rows if r["p"] is not None), key=lambda r: r["p"])
    running = 0
    for index, row in enumerate(valid):
        running = min(1, max(running, (len(valid) - index) * row["p"]))
        row["p_holm"] = running
        row["reject_holm"] = bool(running < ALPHA)


def lead_comparison(m):
    return comparison(m.winner.eq(m.first_player).sum(),
                      (m.winner.notna() & m.winner.ne(m.first_player)).sum(), m.is_draw.sum())


def dice_analysis(m, e):
    rolls = e[e.event_type.eq("normal_roll")]
    matrix = (pd.crosstab(rolls.match_id, rolls.dice_value)
              .reindex(index=m.match_id, columns=range(1, 7), fill_value=0).to_numpy())
    observed = matrix.sum(axis=0)
    n = int(observed.sum())
    expected = np.full(6, n / 6)
    test = chisquare(observed, expected)
    rng = np.random.default_rng(BOOT_SEED)
    samples = np.empty((BOOT_REPEATS, 6))
    for i in range(BOOT_REPEATS):
        totals = matrix[rng.integers(0, len(matrix), len(matrix))].sum(axis=0)
        samples[i] = totals / totals.sum()
    bounds = np.quantile(samples, [.025, .975], axis=0).T
    return {"n": n, "chi2": float(test.statistic), "df": 5, "p": float(test.pvalue),
            "cohen_w": math.sqrt(test.statistic / n), "bootstrap_seed": BOOT_SEED,
            "bootstrap_repeats": BOOT_REPEATS,
            "faces": [{"face": i + 1, "observed": int(observed[i]), "expected": float(expected[i]),
                       "difference": float(observed[i] - expected[i]), "rate": float(observed[i] / n),
                       "cluster_ci": bounds[i].tolist()} for i in range(6)]}


def describe(s):
    return {"n": len(s), "mean": float(s.mean()), "median": float(s.median())}


def analyze(m, e):
    m = m.assign(combo=combinations(m))
    rq1, lead, position = {}, {}, {}
    for combo, group in m.groupby("combo", sort=False):
        low, high = combo.split("-")
        mixed = low != high
        a_seat = group.p1_difficulty.eq(high).astype(int) if mixed else pd.Series(0, index=group.index)
        a = group.winner.eq(a_seat)
        b = group.winner.notna() & ~a
        rq1[combo] = {"a": high if mixed else "P0", "b": low if mixed else "P1",
                      **comparison(a.sum(), b.sum(), group.is_draw.sum())}
        lead[combo] = lead_comparison(group)
        if mixed:
            high_first = group.first_player.eq(a_seat)
            first = comparison(a[high_first].sum(), b[high_first].sum(), group.is_draw[high_first].sum())
            second = comparison(a[~high_first].sum(), b[~high_first].sum(), group.is_draw[~high_first].sum())
            table = [[row["a_all"]["wins"], row["b_all"]["wins"]] for row in (first, second)]
            position[combo] = {"high_first": first, "high_second": second,
                               "gap_decisive": first["a_decisive"]["rate"] - second["a_decisive"]["rate"],
                               "p": float(fisher_exact(table).pvalue)}
    holm([rq1[c] for c in position])
    overall = lead_comparison(m)
    holm([overall, *lead.values(), *position.values()])
    players = pd.concat([
        pd.DataFrame({"match_id": m.match_id, "combo": m.combo, "difficulty": m[f"p{p}_difficulty"],
                      "won": m.winner.eq(p), "draw": m.is_draw, "score": m[f"p{p}_total_score"],
                      "attacks": m[f"p{p}_attacks"], "shields": m[f"p{p}_shields"],
                      "reroll": m[f"p{p}_reroll_used"]})
        for p in (0, 1)], ignore_index=True)
    levels = {}
    for level in LEVELS:
        group = players[players.difficulty.eq(level)]
        levels[level] = {"score": describe(group.score), "reroll": rate(group.reroll.sum(), len(group)),
                         "win_by_reroll": {str(bool(used)): rate(g.won.sum(), len(g))
                                           for used, g in group.groupby("reroll")}}
    paired = {}
    winner = players[players.won].set_index("match_id")
    loser = players[~players.won & ~players.draw].set_index("match_id")
    for col in ("attacks", "shields", "score"):
        paired[col] = {"winner": describe(winner[col]), "loser": describe(loser[col]),
                       "difference": describe(winner[col] - loser[col])}
    correlates = players[["attacks", "shields", "score", "won"]].corr(method="spearman")
    return {"alpha": ALPHA, "rq1": rq1, "rq2": {"overall": overall, "by_combo": lead, "mixed": position},
            "rq3": dice_analysis(m, e), "strategy": {"turns": describe(m.turn_count),
            "turns_by_combo": {c: describe(g.turn_count) for c, g in m.groupby("combo")},
            "by_difficulty": levels, "paired": paired,
            "spearman_descriptive": correlates.to_dict()}}, m, players
