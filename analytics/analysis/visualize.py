from pathlib import Path
import os

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt

FIGURES = ("mixed_win_ci", "combination_outcomes", "same_level_first", "mixed_first_second",
           "dice_faces", "turn_distribution", "score_distribution", "paired_strategy", "reroll_rate")


def visualize(stats, matches, players, folder):
    folder.mkdir(parents=True, exist_ok=True)
    font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "malgun.ttf"
    korean = font.is_file()
    if korean:
        font_manager.fontManager.addfont(str(font))
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    plt.rcParams["axes.unicode_minus"] = False

    translations = {"Higher": "상위 난이도", "Lower": "하위 난이도", "Higher / P0": "상위 / P0", "Lower / P1": "하위 / P1", "Draw": "무승부", "First": "선공", "Second": "후공", "Higher plays first": "상위 난이도 선공", "Higher plays second": "상위 난이도 후공", "Expected": "기대값", "Decisive win (%)": "무승부 제외 승률 (%)", "All matches (%)": "전체 경기 비율 (%)", "Rolls": "굴림 횟수", "Turns": "턴 수", "Points": "점수", "Mean per player": "플레이어당 평균", "Players (%)": "플레이어 비율 (%)", "Die face": "주사위 눈", "Combo": "난이도 조합", "Difficulty": "난이도", "Attacks": "공격", "Shields": "실드", "Reroll used": "리롤 사용"}
    def tr(label):
        return translations.get(label, label) if korean else label

    def level_label(name):
        if korean:
            for en, ko in (("easy", "쉬움"), ("normal", "보통"), ("hard", "어려움")):
                name = name.replace(en, ko)
        return name

    def save(name, ax, ko, en, ylabel):
        ax.set(title=ko if korean else en, ylabel=tr(ylabel))
        ax.grid(axis="y", alpha=.22)
        ax.figure.tight_layout()
        ax.figure.savefig(folder / f"{name}.png", dpi=150)
        plt.close(ax.figure)

    def bars(labels, series, unit="%"):
        _, ax = plt.subplots(figsize=(10, 4.8))
        width = .78 / len(series)
        for j, (label, values, cis) in enumerate(series):
            positions = [i + width * (j - (len(series) - 1) / 2) for i in range(len(labels))]
            yerr = None if cis is None else [[max(0, v - c[0]) for v, c in zip(values, cis)],
                                            [max(0, c[1] - v) for v, c in zip(values, cis)]]
            ax.bar(positions, values, width, label=tr(label), yerr=yerr, capsize=3 if cis else 0)
        ax.set_xticks(range(len(labels)), labels)
        ax.set_ylim(bottom=0)
        if unit == "%":
            ax.set_ylim(0, 100)
        ax.legend()
        return ax

    def rates(label, rows):
        return label, [100 * r["rate"] for r in rows], [[100 * x for x in r["ci"]] for r in rows]

    def labels(groups, decisive=False):
        return [f"{level_label(name)}\n(n={row['a_decisive']['n'] if decisive else row['n']:,})" for name, row in groups.items()]

    all_rows = stats["rq1"]
    mixed = {k: all_rows[k] for k in stats["rq2"]["mixed"]}
    ax = bars(labels(mixed, True), [rates("Higher", [r["a_decisive"] for r in mixed.values()]),
                             rates("Lower", [r["b_decisive"] for r in mixed.values()])])
    save(FIGURES[0], ax, "혼합 난이도 승률과 95% 신뢰구간", "Mixed difficulty wins and 95% CI", "Decisive win (%)")
    ax = bars(labels(all_rows), [("Higher / P0", [r["a_all"]["rate"] * 100 for r in all_rows.values()], None),
              ("Lower / P1", [r["b_all"]["rate"] * 100 for r in all_rows.values()], None),
              ("Draw", [r["draws"] / r["n"] * 100 for r in all_rows.values()], None)])
    save(FIGURES[1], ax, "난이도 조합별 경기 결과", "Outcomes by matchup", "All matches (%)")
    same = {k: r for k, r in stats["rq2"]["by_combo"].items() if k not in mixed}
    ax = bars(labels(same, True), [rates("First", [r["a_decisive"] for r in same.values()]),
                            rates("Second", [r["b_decisive"] for r in same.values()])])
    save(FIGURES[2], ax, "동일 난이도 선공과 후공 승률", "Same difficulty turn order", "Decisive win (%)")
    pos = stats["rq2"]["mixed"]
    pos_labels = [f"{level_label(k)}\n{'선공/후공' if korean else 'first/second'} n={r['high_first']['a_decisive']['n']:,}/{r['high_second']['a_decisive']['n']:,}" for k, r in pos.items()]
    ax = bars(pos_labels, [rates("Higher plays first", [r["high_first"]["a_decisive"] for r in pos.values()]),
                             rates("Higher plays second", [r["high_second"]["a_decisive"] for r in pos.values()])])
    save(FIGURES[3], ax, "높은 난이도의 선공과 후공 비교", "Higher difficulty by starting order", "Decisive win (%)")
    dice = stats["rq3"]
    faces = dice["faces"]
    ax = bars([r["face"] for r in faces], [(f"{'관측값' if korean else 'Observed'} (n={dice['n']:,})", [r["observed"] for r in faces], None),
              ("Expected", [r["expected"] for r in faces], None)], "count")
    ax.set_xlabel(tr("Die face"))
    save(FIGURES[4], ax, "일반 굴림의 관측값과 기대값", "Normal rolls vs uniform expectation", "Rolls")
    for frame, field, group, name, ko, en, unit in [
        (matches, "turn_count", "combo", FIGURES[5], "조합별 턴 수 분포", "Turns by matchup", "Turns"),
        (players, "score", "difficulty", FIGURES[6], "난이도별 최종 점수", "Final score by difficulty", "Points")
    ]:
        grouped = list(frame.groupby(group, sort=False))
        _, ax = plt.subplots(figsize=(11, 4.8))
        ax.boxplot([g[field] for _, g in grouped], tick_labels=[f"{level_label(k)}\n(n={len(g):,})" for k, g in grouped])
        ax.set_xlabel(tr(group.title()))
        save(name, ax, ko, en, unit)
    paired = stats["strategy"]["paired"]
    metrics = [paired[k] for k in ("attacks", "shields")]
    ax = bars([tr("Attacks"), tr("Shields")], [(f"{({'winner': '승자', 'loser': '패자'}[key] if korean else key)} (n={metrics[0][key]['n']:,}{'쌍' if korean else ' pairs'})",
              [m[key]["mean"] for m in metrics], None) for key in ("winner", "loser")], "count")
    save(FIGURES[7], ax, "승자와 패자의 공격·실드", "Winner and loser strategy", "Mean per player")
    levels = stats["strategy"]["by_difficulty"]
    ax = bars([f"{level_label(k)}\n(n={r['reroll']['n']:,})" for k, r in levels.items()],
              [("Reroll used", [100 * r["reroll"]["rate"] for r in levels.values()], None)])
    save(FIGURES[8], ax, "난이도별 리롤 사용률", "Reroll use by difficulty", "Players (%)")
    return "Malgun Gothic" if korean else "English (Malgun Gothic unavailable)"
