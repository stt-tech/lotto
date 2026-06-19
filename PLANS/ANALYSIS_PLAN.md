# 统一分析子计划 (Analysis Plan)

> 所属主项目：`PLAN.md`
> 适用游戏：双色球 (`--game ssq`) / 大乐透 (`--game dlt`)
> 本文件涵盖：数据获取清洗 → 频率/形态/走势分析 → 热度反推 → 时序分析

---

## 一、分析模块总览

```
原始数据 (ssq.db / dlt.db)
    │
    ├─→ frequency.py      频率分析（冷热号、遗漏值）       ✅ 通用
    ├─→ pattern.py         形态分析（奇偶/大小/和值/连号/跨度/AC/区间） ✅ 通用
    ├─→ trend.py           走势分析（位置走势、热力图、遗漏走势） ✅ 通用
    ├─→ report.py          报告生成（综合报告格式化输出）   ✅ 通用
    ├─→ popularity_reverse.py  热度反推（从头奖注数反推"被购买热度"） ✅ 通用
    └─→ temporal_analysis.py   时序分析（运营策略时间序列变化） ✅ 完全一致
```

---

## 二、游戏参数差异

所有分析模块通过 `game` 参数从 `GAME_CONFIGS` 获取配置，核心差异：

| 参数 | 双色球 (ssq) | 大乐透 (dlt) | 影响模块 |
|------|-------------|-------------|---------|
| `main_count` | 6 | 5 | frequency, pattern, trend, popularity_reverse |
| `main_range` | 1-33 | 1-35 | frequency, pattern, trend |
| `sub_count` | 1 | 2 | frequency, pattern, trend, popularity_reverse |
| `sub_range` | 1-16 | 1-12 | frequency, pattern, trend |
| `big_threshold` | ≥17 | ≥18 | pattern |
| `zones` | 1-11/12-22/23-33 | 1-12/13-23/24-35 | pattern |
| `db_path` | data/ssq.db | data/dlt.db | 所有模块 |

---

## 三、模块详解

### 2.1 频率分析 `analyzer/frequency.py`

| 函数 | 功能 | 适配方式 |
|------|------|---------|
| `count_main_frequency()` | 主区号码总出现次数 | `main_range` + `main_count` 驱动 |
| `count_sub_frequency()` | 副区号码总出现次数 | `sub_range` + `sub_count` 驱动 |
| `recent_frequency()` | 最近 N 期频率 | 同上 + `window` 参数 |
| `classify_numbers()` | 冷/温/热号分类 | `HOT_THRESHOLD` / `COLD_THRESHOLD` |
| `calculate_miss()` | 当前遗漏值 | 通用逻辑 |
| `find_max_miss()` | 历史最大遗漏 | 通用逻辑 |
| `main_positions_frequency()` | 位置频率 | `main_count` 驱动 |

**SSQ vs DLT 差异**：SSQ主区6个位置(pos_1~pos_6)，DLT主区5个位置(pos_1~pos_5)。

### 2.2 形态分析 `analyzer/pattern.py`

| 函数 | 功能 | SSQ | DLT |
|------|------|-----|-----|
| `odd_even_ratio()` | 奇偶比 | 0:6 ~ 6:0（6号） | 0:5 ~ 5:0（5号） |
| `big_small_ratio()` | 大小比 | ≥17 为大（6号） | ≥18 为大（5号） |
| `sum_values()` / `sum_stats()` | 和值统计 | 范围 21-183 | 范围 15-165 |
| `consecutive_count()` | 连号组数 | 最多3组（6号） | 最多2组（5号） |
| `zone_distribution()` | 三区间 | 1-11/12-22/23-33 | 1-12/13-23/24-35 |
| `span()` | 跨度 | 最大-最小 | 最大-最小（同逻辑） |
| `ac_value()` / `ac_values()` | AC 值 | 同算法 | 同算法 |
| `sub_odd_even()` | 副区奇偶 | 蓝球1个 | 后区2个 |
| `sub_big_small()` | 副区大小 | 1-8小/9-16大 | 1-6小/7-12大 |

### 2.3 走势分析 `analyzer/trend.py`

| 函数 | 功能 | SSQ | DLT |
|------|------|-----|-----|
| `main_trend_data()` | 主区趋势 | 6位置 | 5位置 |
| `sub_trend_data()` | 副区趋势 | 蓝球1个 | 后区2个 |
| `sum_trend_data()` | 和值趋势 | 同逻辑 | 同逻辑 |
| `heatmap_data()` | 热力图 | 33+16列 | 35+12列 |
| `miss_trend_data()` | 遗漏走势 | 33个号 | 35个号 |

### 2.4 报告生成 `analyzer/report.py`

根据 `game` 参数动态输出：
- 标题：`双色球` / `大乐透`
- 主区数量描述：`6奇x偶` / `5奇x偶`
- 区间标签：根据 `zones` 配置
- 图标：`🔵`(SSQ蓝球) / `🟡`(DLT后区)

### 2.5 热度反推 `analyzer/popularity_reverse.py`

**核心逻辑**（与游戏无关）：
```
hot_score(号码) = Σ(该号出现期数 × ln(头奖注数+1)) / Σ(ln(头奖注数+1))
```

| 函数 | 功能 | 适配 |
|------|------|------|
| `estimate_main_hot_scores()` | 主区热度分 | `main_count` + `main_range` |
| `estimate_sub_hot_scores()` | 副区热度分 | `sub_count` + `sub_range` |
| `classify_by_hotness()` | 冷热门分类 | 通用 |
| `estimate_combo_coldness()` | 组合冷门度 | 通用 |
| `hot_combination_templates()` | 热门模板识别 | 通用 |

### 2.6 时序分析 `analyzer/temporal_analysis.py`

**完全一致**，不依赖任何游戏参数。仅使用：
- `draw_num`（期号→年份）
- `first_prize_count`（头奖注数）
- `sales`（销售额）
- `pool`（奖池金额）
- `draw_date`（开奖日期→月份）

---

## 四、数据层依赖

| 数据 | 来源 | 用途 | 两游戏通用 |
|------|------|------|-----------|
| 开奖号码 | 500.com | 频率/形态/走势 | ✅ 相同字段名(`main_1~N`) |
| 一等奖注数 | 500.com | 热度反推、时序分析 | ✅ |
| 销售额 | 500.com | 时序分析、相关性 | ✅ |
| 奖池 | 500.com | 时序分析、状态判定 | ✅ |

---

## 五、模块依赖关系

```
ssq.db / dlt.db
  ├─→ frequency.py ──→ report.py
  ├─→ pattern.py   ──→ report.py
  ├─→ trend.py     ──→ report.py
  ├─→ popularity_reverse.py ──→ predictor/operator_model.py
  └─→ temporal_analysis.py  ──→ predictor/dynamic_controller.py
```

分析层只向下依赖数据库，不依赖预测层。

---

## 六、迭代状态

| 模块 | 状态 | 备注 |
|------|------|------|
| frequency.py | ✅ 通用 | 差异化参数驱动 |
| pattern.py | ✅ 通用 | 差异化参数驱动 |
| trend.py | ✅ 通用 | 差异化参数驱动 |
| report.py | ✅ 通用 | 动态输出 |
| popularity_reverse.py | ✅ 通用 | 差异化参数驱动 |
| temporal_analysis.py | ✅ 通用 | 完全一致 |
