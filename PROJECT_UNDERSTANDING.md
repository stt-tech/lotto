# Project Understanding

## 一句话定位
> 基于"运营方以利润最大化为目标、开奖前掌握全部购买数据"的核心假设，预测双色球和大乐透开奖号码的**社会-技术系统预测模型**。

## 核心假设
| # | 假设 | 说明 |
|---|------|------|
| H1 | 先售票后开奖 | 运营方停售后已知全部购买数据 |
| H2 | 利润最大化 | 选购买人数最少的组合开奖 |
| H3 | 持续购买 | 制造中奖希望让彩民持续购买 |
| H4 | 动态概率 | 中奖概率非固定，运营方动态调整 |
| H5 | 内部人跟随 | 10+注一等奖可能是内部人利用信息优势 |
| H6 | 春节清池 | 春节前运营方刻意派发大奖清空奖池 |

## 预测类型
| Type | 说明 | 命令 |
|------|------|------|
| Type1 单注 | 若干注单式号码，最小投入覆盖最大可能 | `predict_operator.py` / `predict_coverage.py` |
| Type2 复式 | N+M 复式推荐，自动组合为多注 | `predict_coverage.py --type 2` |

## 项目架构
```
lotto/
├── config.py           # GAME_CONFIGS 双游戏配置
├── db/                 # SQLite（results + prediction_sessions + predictions）
├── fetcher/            # 500.com 数据抓取
├── analyzer/           # 频率/形态/走势/热度反推/时序分析
├── predictor/          # OPI/统计/动态控制/集成/回测/覆盖
├── scripts/            # 8个运行脚本
├── web/                # 静态HMTL前端
└── PLANS/              # Plan + ADRs
```

## 预测流程
```
ensure_data_fresh() → 自动增量更新数据
  ↓
run prediction → 写入 DB (predictions表) + 保存 txt
  ↓
check_results() → 开奖后自动对比（待实现）
  ↓
export_web_data() → 导出 JSON → web/ 展示
```

## 命令速查
```bash
# 预测
python scripts/predict_operator.py --game ssq --official
python scripts/predict_coverage.py --game dlt --budget 100

# 数据
python scripts/update.py --game ssq
python scripts/check_results.py --game ssq
python scripts/export_web_data.py

# Web
cd web && python3 -m http.server 8000
```

## 关键文件索引
| 文件 | 说明 |
|------|------|
| `config.py` | GAME_CONFIGS 双游戏配置字典 |
| `db/schema.py` | 数据库建表 + create_session/save_prediction |
| `predictor/operator_model.py` | OPI 评分核心 |
| `predictor/dynamic_controller.py` | 运营状态判定（累积/维稳/派奖） |
| `predictor/coverage.py` | 复合号码覆盖算法 |
| `PLANS/ADR/ADR-008-real-world-context-model.md` | 真实世界八维模型 |

## ADR 索引
| # | 标题 | 状态 |
|---|------|------|
| 001 | 预测存储 | ✅ |
| 002 | 自动更新 | ✅ |
| 003 | 开奖对比 | ✅ |
| 004 | Web前端 | ✅ |
| 005 | 云端托管 | 📋 |
| 006 | 内部人建模(H5) | 📋 |
| 007 | 春节清池(H6) | 📋 |
| 008 | 八维上下文 | 📋 |
