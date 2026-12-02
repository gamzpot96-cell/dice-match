import csv

from visualize import FIGURES


def percent(value):
    return "—" if value is None else f"{value:.2%}"


def interval(row):
    return f"{percent(row['rate'])} [{percent(row['ci'][0])}, {percent(row['ci'][1])}]"


def pvalue(row, key="p"):
    value = row.get(key)
    return "—" if value is None else f"{value:.6g}"


def write_report(folder, meta, validation, stats, font):
    rq1, rq2, dice, strategy = (stats[k] for k in ("rq1", "rq2", "rq3", "strategy"))
    lines = [
        "# Dice Match AI 시뮬레이션 분석", "", "**사람의 최종 검수 전 초안**", "",
        "## 목적과 실험 설계", "",
        "AI 난이도별 승률, 선공 효과, 일반 주사위 눈의 분포를 조사했다. 규칙 기반 AI 시뮬레이션을 사용했다.",
        f"본실험 {meta['succeeded']:,}경기와 이벤트 {meta['eventRows']:,}개를 분석했다. 실패 {meta['failed']}경기다.",
        f"소스는 `analytics/output/step23-main`의 네 파일이다. 엔진 {meta['engineVersion']}, "
        f"시뮬레이터 {meta['simulatorVersion']}, {meta['rngAlgorithm']}, 기본 시드 {meta['baseSeed']}, "
        f"커밋 `{meta['gitCommit']}`을 사용했다. 조합·좌석·선공 배정은 검증을 통과했다.", "",
        "## 데이터 품질", "",
        f"검사 {len(validation['checks'])}개 중 {validation['passed']}개 통과. "
        f"CSV로 검증할 수 없는 항목은 {', '.join(validation['unverifiable'])}이다.", "",
        "## 분석 방법", "",
        f"유의수준 {stats['alpha']:.2f}. 승률 구간은 95% Wilson이며, 전체 경기와 무승부 제외 분모를 구분했다. "
        "정확 양측 이항검정은 무승부를 제외한다. 혼합 조합의 선공 조건 비교에는 양측 Fisher 정확검정을 사용했다. "
        "Holm 보정은 RQ1의 혼합 3개와 RQ2의 전체·조합별·조건별 10개 검정에 각각 적용했다. RQ2는 전체 1개, 조합별 6개, 혼합 선공 조건 비교 3개를 하나의 검정 집단으로 처리했다. Wilson 구간은 개별 95% 구간이며 다중검정 보정 구간이 아니다.", "",
        "## RQ1 난이도와 승률", "",
        "| 조합 | 비교 순서 | 경기 | 무승부 | 승수 | 전체 승률 및 CI | 무승부 제외 승률 및 CI | 전체 차이 | p | Holm p |",
        "| --- | --- | ---: | ---: | --- | --- | --- | ---: | ---: | ---: |"
    ]
    with (folder / "summary.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["combination", "matches", "draws", "a", "b", "a_wins", "b_wins", "a_all_rate",
                         "b_all_rate", "a_decisive_rate", "b_decisive_rate", "gap_all", "p_exact", "p_holm"])
        for combo, r in rq1.items():
            a, b = r["a_all"], r["b_all"]
            ad, bd = r["a_decisive"], r["b_decisive"]
            mixed = combo in rq2["mixed"]
            lines.append(f"| {combo} | {r['a']} / {r['b']} | {r['n']} | {r['draws']} | "
                         f"{a['wins']} / {b['wins']} | {interval(a)} / {interval(b)} | "
                         f"{interval(ad)} / {interval(bd)} | {r['gap_all'] * 100:+.2f} pp | "
                         f"{pvalue(r) if mixed else '—'} | {pvalue(r, 'p_holm')} |")
            writer.writerow([combo, r["n"], r["draws"], r["a"], r["b"], a["wins"], b["wins"], a["rate"],
                             b["rate"], ad["rate"], bd["rate"], r["gap_all"], r["p"] if mixed else None, r.get("p_holm")])
    lines += ["", "## RQ2 선공과 후공", "",
              "| 조합 | 선공/후공 승수 | 무승부 | 전체 승률 및 CI | 무승부 제외 승률 및 CI | p | Holm p |",
              "| --- | --- | ---: | --- | --- | ---: | ---: |"]
    for combo, r in {"전체": rq2["overall"], **rq2["by_combo"]}.items():
        a, b = r["a_all"], r["b_all"]
        lines.append(f"| {combo} | {a['wins']} / {b['wins']} | {r['draws']} | "
                     f"{interval(a)} / {interval(b)} | {interval(r['a_decisive'])} / {interval(r['b_decisive'])} | "
                     f"{pvalue(r)} | {pvalue(r, 'p_holm')} |")
    lines += ["", "| 혼합 조합 | 상위 난이도 선공 시 승률 및 CI | 후공 시 승률 및 CI | 차이 | Fisher p | Holm p |",
              "| --- | --- | --- | ---: | ---: | ---: |"]
    for combo, r in rq2["mixed"].items():
        lines.append(f"| {combo} | {interval(r['high_first']['a_decisive'])} | "
                     f"{interval(r['high_second']['a_decisive'])} | {100 * r['gap_decisive']:+.2f} pp | "
                     f"{pvalue(r)} | {pvalue(r, 'p_holm')} |")
    lines += ["", "## RQ3 일반 굴림", "",
              f"표본 {dice['n']:,}. χ²={dice['chi2']:.4f}, 자유도 {dice['df']}, "
              f"p={pvalue(dice)}, Cohen w={dice['cohen_w']:.5f}.",
              f"경기 단위 복원추출 {dice['bootstrap_repeats']:,}회, 시드 {dice['bootstrap_seed']}. 구간은 눈별 95% 백분위 구간이다. 전체 경기를 복원추출하여 경기 내 의존성을 일부 반영하지만 조합·좌석·선공별 고정 배정은 보존하지 않는다. 보조적인 탐색 결과이며 동시 신뢰구간이 아니다.", "",
              "| 눈 | 관측 | 기대 | 관측−기대 | 비율 | 경기 군집 CI |", "| ---: | ---: | ---: | ---: | ---: | --- |"]
    for row in dice["faces"]:
        lines.append(f"| {row['face']} | {row['observed']:,} | {row['expected']:,.2f} | "
                     f"{row['difference']:+.2f} | {percent(row['rate'])} | "
                     f"{percent(row['cluster_ci'][0])} ~ {percent(row['cluster_ci'][1])} |")
    turns = strategy["turns"]
    lines += ["", "## 추가 전략 분석", "",
              f"경기당 턴 수 평균 {turns['mean']:.2f}, 중앙값 {turns['median']:.1f}."]
    for key, row in strategy["turns_by_combo"].items():
        lines.append(f"- {key} 평균 {row['mean']:.2f}턴, 중앙값 {row['median']:.1f}턴")
    for level, r in strategy["by_difficulty"].items():
        conditions = ", ".join(f"{'사용' if used == 'True' else '미사용'} {percent(rr['rate'])} (n={rr['n']:,})"
                               for used, rr in r["win_by_reroll"].items())
        lines.append(f"- {level} 최종 점수 평균 {r['score']['mean']:.2f}, 중앙값 {r['score']['median']:.1f}, "
                     f"리롤 사용률 {percent(r['reroll']['rate'])}. 사용 여부별 승률 {conditions}.")
    for key, r in strategy["paired"].items():
        lines.append(f"- {key} 승자 평균 {r['winner']['mean']:.2f}, 패자 평균 {r['loser']['mean']:.2f}, "
                     f"같은 경기 내 평균 차이 {r['difference']['mean']:+.2f} (n={r['winner']['n']:,}).")
    lines += ["", "플레이어 행의 Spearman 상관은 기술 통계다. 같은 경기의 두 좌석을 독립 표본으로 검정하지 않았다. "
              "상관 행렬은 statistics.json에 있다.", "", "## 주요 시각화", "", f"그래프 글꼴은 {font}이다.", ""]
    for name in FIGURES:
        lines.extend([f"![{name}](figures/{name}.png)", ""])
    significant = [c for c, r in rq1.items() if r.get("reject_holm")]
    significant_positions = [c for c, r in rq2["mixed"].items() if r.get("reject_holm")]
    lines += ["## 통계적 해석과 한계", "",
              f"RQ1 보정 후 유의한 조합은 {', '.join(significant) or '없음'}이다. "
              f"전체 선공 효과의 보정 전 p는 {pvalue(rq2['overall'])}, Holm p는 {pvalue(rq2['overall'], 'p_holm')}이며, "
              f"혼합 조건 비교에서 보정 후 유의한 조합은 {', '.join(significant_positions) or '없음'}이다.",
              "리롤 사용률은 플레이어 단위 기술 통계이며 동일 경기의 좌석 간 의존성을 고려하지 않은 Wilson 구간은 추론에 사용하지 않는다. 리롤 그래프에는 구간을 표시하지 않았다. 균형 배정은 실험 조건의 속성이다. 관측 승률은 별도로 추정했다.",
              "경기 진행과 종료 조건은 관측 굴림 수를 바꾼다. 카이제곱 독립성 가정에 제약이 있어 탐색적으로 해석한다. "
              "기각하지 못한 결과만으로 완전한 공정성을 확증할 수 없다.",
              "공격·실드·리롤의 빈도는 난이도 정책과 경기 상황에 좌우된다. 관측 연관성에서 인과를 추론할 수 없다. "
              "실제 이용자 행동과 만족도는 연구 범위 밖이다.", "",
              "## 재현 방법", "",
              "원본 CSV가 없다면 [분석 README](../README.md)의 기준 커밋 재생성 절차를 따른다.", "", "`analytics/.venv/Scripts/python.exe analytics/analysis/run_analysis.py`", ""]
    (folder / "analysis_report.md").write_text("\n".join(lines), encoding="utf-8")
