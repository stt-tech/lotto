# ADR-001: 预测结果持久化存储

## 状态
已实现 ✅

## 上下文
当前预测结果仅保存为 `analysis_output/*.txt` 文本文件，存在以下问题：
1. 结果无法被程序化查询和回溯
2. 无法将预测与实际开奖结果进行自动对比
3. 无法统计历史预测准确率
4. 跨期预测趋势无法追踪

**开发阶段特殊需求**：
- 开发过程中会**频繁运行预测**（同一期号可能预测几十次）
- 需要区分"调试时的测试预测"和"正式预测"
- 需要追踪**每次运行时的参数/模型版本**
- 需要关联**同一次运行**中的 Type1 和 Type2 输出

## 决策

### 核心设计：session 机制

每次运行预测脚本生成一个 **session**（UUID），同一次运行中的所有输出共享同一个 session_id。

```
一次运行 (session_id = uuid4)
  ├─ Type1 单注预测 (prediction_type='coverage_single')
  ├─ Type2 复式推荐 (prediction_type='coverage_compound')
  └─ Type1 运营方预测 (prediction_type='operator')
```

### 表结构

```sql
-- 预测会话：一次运行的上下文
CREATE TABLE prediction_sessions (
    id            TEXT PRIMARY KEY,             -- UUID
    game          TEXT NOT NULL,                -- 'ssq' / 'dlt'
    draw_num      TEXT NOT NULL,                -- 期号
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_official   INTEGER DEFAULT 0,            -- 0=测试 1=正式
    notes         TEXT,                          -- 本次运行备注
    git_commit    TEXT,                          -- 代码版本（开发阶段追踪用）
    parameters    TEXT,                          -- 全局参数JSON（pool_size, budget, seed等）
    stage_info    TEXT                           -- 运营阶段JSON
);

-- 预测结果：每条记录是一组预测号码
CREATE TABLE predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL,               -- → prediction_sessions.id
    prediction_type TEXT NOT NULL,               -- 'operator' / 'coverage_single' / 'coverage_compound'

    -- 预测内容
    main_numbers    TEXT NOT NULL,               -- JSON [[1,2,3,4,5,6], ...]
    sub_numbers     TEXT NOT NULL,               -- JSON [[7],...] 或 [[7,10],...]
    ticket_count    INTEGER,                     -- 单式注数
    total_cost      REAL,                        -- 费用

    -- OPI
    avg_opi         REAL,
    opi_breakdown   TEXT,                        -- JSON

    -- 策略元数据
    strategy_desc   TEXT,                        -- 人类可读的描述
    strategy_params TEXT,                        -- 该策略的参数JSON

    -- 实际结果（开奖后回填）
    actual_main     TEXT,                        -- 实际开奖主号码JSON
    actual_sub      TEXT,                        -- 实际开奖副号码JSON
    match_detail    TEXT,                        -- JSON: 匹配明细（每注中了几个号）
    best_prize      TEXT,                        -- 最高中奖奖级
    prize_count     INTEGER DEFAULT 0,           -- 中奖注数
    total_prize     REAL DEFAULT 0,              -- 中奖金额

    checked_at      TIMESTAMP,                   -- 对比时间
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (session_id) REFERENCES prediction_sessions(id)
);

CREATE INDEX idx_pred_session ON predictions(session_id);
CREATE INDEX idx_pred_game_draw ON predictions(session_id, prediction_type);
```

### 开发阶段的使用方式

```
场景: 调试模型参数
  run 1 (测试) → session_id=A, is_official=0
  run 2 (测试) → session_id=B, is_official=0
  run 3 (正式) → session_id=C, is_official=1
  run 4 (测试) → session_id=D, is_official=0

  查询: SELECT * FROM prediction_sessions 
        WHERE draw_num='2026070' AND is_official=1
  → 返回C，即最终正式预测

  查询: SELECT * FROM prediction_sessions 
        WHERE draw_num='2026070' AND is_official=0
  → 返回A,B,D，即调试记录
```

### 关联方式

| 维度 | 字段 | 查询示例 |
|------|------|---------|
| 期号 | `prediction_sessions.draw_num` | 同一期所有预测 |
| 时间 | `prediction_sessions.created_at` | 某天/某时段预测 |
| 正式/测试 | `prediction_sessions.is_official` | 仅正式预测 |
| 代码版本 | `prediction_sessions.git_commit` | 某版本代码产生的预测 |
| 同次运行 | `predictions.session_id` | 一次运行的所有策略 |
| 参数 | `prediction_sessions.parameters` | 特定参数下的预测 |

### 收益
- 可区分测试/正式预测，不影响统计
- 可追踪代码版本对预测结果的影响
- 可回溯任意参数组合下的预测
- 可自动对比预测 vs 实际，计算命中率

### 成本
- 单次存储开销约 2KB/条（含session），可忽略
- 需在脚本中生成 UUID 和管理 session

## 替代方案

| 方案 | 优点 | 缺点 |
|------|------|------|
| 单表无session | 简单 | 无法区分同次运行的不同策略 |
| 多表+session ✅ | 灵活、可溯源 | 需多维护一个表 |
| JSON文件+目录 | 零SQL依赖 | 查询慢、无关联 |

## 结论
采用 **双表设计（prediction_sessions + predictions）**，每次运行生成 UUID session。
开发阶段 `is_official=0`，确认后手动标记或使用 `--official` 参数。
