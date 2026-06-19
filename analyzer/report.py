"""统一分析报告生成 — 支持双色球和大乐透"""

from typing import Dict, List

from config import get_game_config
from analyzer.frequency import (
    generate_frequency_report,
    recent_frequency,
)
from analyzer.pattern import generate_pattern_report


def format_report(records: List[Dict], game='ssq') -> str:
    cfg = get_game_config(game)
    name = cfg['name']
    mc = cfg['main_count']
    sc = cfg['sub_count']
    freq = generate_frequency_report(records, game)
    pattern = generate_pattern_report(records, game)
    total = len(records)

    lines = []
    def L(s=""):
        lines.append(s)

    L("=" * 60)
    L(f"  {name}数据分析报告")
    L(f"  数据范围: {records[-1]['draw_num']} ({records[-1]['draw_date']})")
    L(f"           → {records[0]['draw_num']} ({records[0]['draw_date']})")
    L(f"  总期数: {total}")
    L("=" * 60)

    # ── 主区频率 ──
    L(f"\n📊 主区频率 TOP 15")
    L("-" * 40)
    for i, (num, cnt) in enumerate(freq["main_top10"][:15], 1):
        pct = cnt / total * 100
        L(f"  {i:2d}. {num:02d}号 → {cnt}次 ({pct:.1f}%)")

    L(f"\n📉 主区低频 BOTTOM 10")
    for num, cnt in freq["main_bottom10"]:
        if cnt > 0:
            pct = cnt / total * 100
            L(f"  {num:02d}号 → {cnt}次 ({pct:.1f}%)")

    # 最近 50 期频率
    L("\n🔥 近期热度（最近 50 期）")
    L("-" * 40)
    L(f"{name}主区热号 TOP 10:")
    for i, (num, cnt) in enumerate(freq["recent_main_top10"], 1):
        L(f"  {i:2d}. {num:02d}号 → {cnt}次")
    L("\n❄️ 冷号（近50期低频）:")
    recent_main_50, _ = recent_frequency(records, window=50, game=game)
    cold = sorted(
        [(n, c) for n, c in recent_main_50.items() if c <= 2],
        key=lambda x: x[1],
    )
    for num, cnt in cold[:10]:
        L(f"  {num:02d}号 → 仅{cnt}次")

    L("\n⏳ 当前遗漏值 TOP 10（主区）")
    for num, miss in list(freq["main_miss"].items())[:10]:
        L(f"  {num:02d}号 → 遗漏 {miss} 期")

    L("\n🏆 历史最大遗漏 TOP 10（主区）")
    for num, miss in list(freq["main_max_miss"].items())[:10]:
        L(f"  {num:02d}号 → 历史最大遗漏 {miss} 期")

    # ── 副区频率 ──
    L(f"\n{'🔵' if game=='ssq' else '🟡'} 副区频率")
    L("-" * 40)
    for num, cnt in freq["sub_top5"]:
        pct = cnt / total * 100
        L(f"  {num:02d}号 → {cnt}次 ({pct:.1f}%)")
    L("\n近期副区:")
    for num, cnt in freq["recent_sub_top5"]:
        L(f"  {num:02d}号 → {cnt}次")
    L("\n副区当前遗漏:")
    for num, miss in list(freq["sub_miss"].items())[:5]:
        L(f"  {num:02d}号 → 遗漏 {miss} 期")

    # ── 形态分析 ──
    L("\n📐 形态分析")
    L("-" * 40)

    oe = pattern["odd_even"]
    L(f"奇偶比分布（主区奇数个数）:")
    for odds, cnt in sorted(oe.items()):
        pct = cnt / total * 100
        L(f"  {odds}奇{mc-odds}偶 → {cnt}次 ({pct:.1f}%)")

    bs = pattern["big_small"]
    L(f"\n大小比分布（主区大号个数 {cfg['big_threshold']}-{max(cfg['main_range'])-1}）:")
    for bigs, cnt in sorted(bs.items()):
        pct = cnt / total * 100
        L(f"  {bigs}大{mc-bigs}小 → {cnt}次 ({pct:.1f}%)")

    ss = pattern["sum_stats"]
    L(f"\n主区和值: 范围 [{ss['min']}, {ss['max']}]，均值 {ss['avg']}")
    L(f"最常见和值: {ss['most_common']}")

    consec = pattern["consecutive"]
    L(f"\n连号组数分布:")
    for groups, cnt in consec.items():
        pct = cnt / total * 100
        L(f"  {groups}组连号 → {cnt}次 ({pct:.1f}%)")

    sp = pattern["span"]
    L(f"\n跨度: 范围 [{sp['min']}, {sp['max']}]，均值 {sp['avg']}")
    L(f"最常见跨度: {sp['most_common']}")

    ac = pattern["ac"]
    L(f"\nAC 值: 范围 [{ac['min']}, {ac['max']}]，均值 {ac['avg']}")

    zones = pattern["zone_distribution"]
    zone_labels = {k: f"{v[0]}-{v[1]}" for k, v in cfg['zones'].items()}
    L(f"\n📐 三区间分布 ({zone_labels['small']} / {zone_labels['medium']} / {zone_labels['large']}):")
    for zone_name, data in zones.items():
        L(f"  {zone_name}:")
        for cnt, freq_c in list(data.items())[:4]:
            pct = freq_c / total * 100
            L(f"    {cnt}个号 → {freq_c}次 ({pct:.1f}%)")

    boe = pattern["sub_odd_even"]
    L(f"\n副区奇偶: 奇 {boe['odd']}次 / 偶 {boe['even']}次")
    bbs = pattern["sub_big_small"]
    L(f"副区大小: 大 {bbs['big']}次 / 小 {bbs['small']}次")

    L("\n" + "=" * 60)
    L("报告生成完毕")
    L("=" * 60)

    return "\n".join(lines)
