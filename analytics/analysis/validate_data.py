import re

import numpy as np

LEVELS = ("easy", "normal", "hard")
MATCH = ("match_id seed p0_difficulty p1_difficulty first_player winner is_draw "
         "p0_total_score p1_total_score p0_lines_won p1_lines_won turn_count "
         "p0_reroll_used p1_reroll_used p0_attacks p1_attacks p0_shields p1_shields").split()
EVENT = "match_id event_id player event_type dice_value original_value".split()
TYPES = {"normal_roll": 274051, "start_shield": 12000, "reward_shield": 61887, "reroll_candidate": 14864}


def combinations(m):
    return m.apply(lambda r: "-".join(sorted((r.p0_difficulty, r.p1_difficulty), key=LEVELS.index)), axis=1)


def validate(m, e, meta, failures, official=True):
    checks = {}

    def check(name, condition):
        checks[name] = bool(condition)

    def integers(values, low, high):
        return values.between(low, high).all() and values.mod(1).eq(0).all()

    def result():
        return {"checks": checks, "passed": sum(checks.values()),
                "failed": [name for name, ok in checks.items() if not ok],
                "unverifiable": ["최고 라인 점수에 의한 동점 판정", "전체 게임판과 실드 배치 불가 시점"]}

    check("files_loaded", True)
    check("matches_schema", list(m.columns) == MATCH)
    check("events_schema", list(e.columns) == EVENT)
    if not all(checks.values()):
        return result()
    check("required_match_fields", not m.drop(columns="winner").isna().any().any())
    check("required_event_fields", not e.drop(columns="original_value").isna().any().any())
    check("metadata_row_counts", meta["succeeded"] == len(m) and meta["eventRows"] == len(e)
          and meta["conditions"]["matches"] == len(m) + len(failures))
    check("zero_failures", meta["failed"] == len(failures) == 0)
    check("unique_match_id", m.match_id.is_unique)
    check("unique_seed", m.seed.is_unique)
    check("match_id_range", set(m.match_id) == set(range(1, len(m) + 1)))
    check("seed_range", set(m.seed) == set(range(meta["baseSeed"], meta["baseSeed"] + len(m))))
    check("event_key", not e.duplicated(["match_id", "event_id"]).any())
    check("event_reference", e.match_id.isin(m.match_id).all())
    seq = e.sort_values(["match_id", "event_id"])
    check("event_sequence", seq.event_id.eq(seq.groupby("match_id").cumcount() + 1).all())
    check("players", m.first_player.isin([0, 1]).all() and e.player.isin([0, 1]).all())
    check("difficulties", m[["p0_difficulty", "p1_difficulty"]].isin(LEVELS).all().all())
    check("event_types", e.event_type.isin(TYPES).all())
    check("dice_values", integers(e.dice_value, 1, 6))
    rerolls = e.event_type.eq("reroll_candidate")
    check("reroll_original", integers(e.loc[rerolls, "original_value"], 1, 6)
          and e.loc[rerolls, "original_value"].ne(e.loc[rerolls, "dice_value"]).all()
          and e.loc[~rerolls, "original_value"].isna().all())
    check("booleans", all(m[c].dtype.kind == "b" for c in ["is_draw", "p0_reroll_used", "p1_reroll_used"]))
    check("winner_draw", (m.winner.isna() | m.winner.isin([0, 1])).all()
          and m.winner.isna().eq(m.is_draw).all())
    for p in (0, 1):
        for suffix, low, high in [("total_score", 0, 90), ("lines_won", 0, 3),
                                  ("attacks", 0, 500), ("shields", 0, 18)]:
            check(f"p{p}_{suffix}_range", integers(m[f"p{p}_{suffix}"], low, high))
    check("turn_range", integers(m.turn_count, 1, 500))
    check("combined_lines", (m.p0_lines_won + m.p1_lines_won).le(3).all())
    line_diff = m.p0_lines_won - m.p1_lines_won
    diff = line_diff.where(line_diff.ne(0), m.p0_total_score - m.p1_total_score)
    check("decidable_winner", m.winner[diff.ne(0)].eq(diff[diff.ne(0)].lt(0).astype(int)).all())
    counts = e.groupby(["match_id", "player", "event_type"]).size()

    def count(kind, player=None):
        subset = counts[counts.index.get_level_values("event_type") == kind]
        if player is not None:
            subset = subset[subset.index.get_level_values("player") == player]
        return subset.groupby(level=0).sum().reindex(m.match_id, fill_value=0).to_numpy()

    start = e[e.event_type.eq("start_shield")]
    check("one_start_shield", np.all(count("start_shield") == 1))
    check("starter_and_first_event", (start.event_id == 1).all()
          and start.player.eq(start.match_id.map(m.drop_duplicates("match_id").set_index("match_id").first_player)).all())
    check("turn_counts", np.all(count("normal_roll") + count("start_shield") == m.turn_count))
    for p in (0, 1):
        reward = count("reward_shield", p)
        initial = count("start_shield", p)
        placed = m[f"p{p}_shields"]
        check(f"p{p}_attack_counts", np.all(reward == m[f"p{p}_attacks"]))
        check(f"p{p}_reroll_counts", np.all(count("reroll_candidate", p) == m[f"p{p}_reroll_used"]))
        # A reward can be generated without a legal placement. The start shield must be placed.
        check(f"p{p}_shield_bounds", placed.ge(initial).all() and placed.le(initial + reward).all())
    if official:
        check("official_size_seed", len(m) == 12000 and len(e) == 362802 and meta["baseSeed"] == 100000)
        check("official_event_counts", e.event_type.value_counts().to_dict() == TYPES)
        check("source_commit", re.fullmatch(r"[0-9a-f]{40}", meta["gitCommit"]) is not None
              and meta["gitCommit"] == "0a885c5e6731b3264a7269d9f0001cfe3489b176")
        check("simulator_and_engine_version", meta["simulatorVersion"] == "1.0.0" and meta["engineVersion"] == "1.2")
        check("rng_algorithm", meta["rngAlgorithm"] == "Mulberry32")
        check("clean_source", meta["gitDirty"] is False)
        if checks["difficulties"]:
            combo = combinations(m)
            check("six_combinations", len(combo.value_counts()) == 6 and combo.value_counts().eq(2000).all())
            lead = m.groupby([combo, "first_player"]).size()
            check("first_player_balance", len(lead) == 12 and lead.eq(1000).all())
            mixed = m[m.p0_difficulty.ne(m.p1_difficulty)]
            blocks = mixed.groupby(["p0_difficulty", "p1_difficulty", "first_player"]).size()
            check("mixed_assignment_balance", len(blocks) == 12 and blocks.eq(500).all())
    return result()
