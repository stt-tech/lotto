# ADR-005: 项目托管与云端运行

## 状态
提议中

## 上下文
项目目前仅在本地 Mac 运行，存在以下限制：
1. 无法定时自动预测（需要手动运行脚本）
2. 无法定时抓取最新数据
3. Web 页面无法对外公开访问
4. 无法在移动设备上查看预测结果
5. 预测结果无法方便地分享

## 决策

### 代码托管：GitHub

| 用途 | 说明 |
|------|------|
| 代码仓库 | github.com/xxx/lotto-predictor |
| Web页面 | GitHub Pages (免费) |
| Issues | 跟踪改进 |
| Actions | CI/定时任务 |

### 云端运行：方案对比

| 方案 | 免费额度 | 定时任务 | 复杂度 | 适合场景 |
|------|---------|---------|-------|---------|
| **GitHub Actions** ✅ | 2000min/月 | cron支持 | 低 | 定时预测+生成Web数据 |
| 自家 NAS | 无限 | cron | 中 | 全量数据存储 |
| VPS (LightSail/EC2) | 有限 | cron | 高 | 需要实时交互 |
| Hugging Face Spaces | 免费CPU | 有限 | 中 | Web demo |
| Google Colab | 免费GPU | 有限 | 中 | 计算密集型任务 |

### 推荐方案：GitHub + GitHub Actions

```
GitHub 仓库 (代码)
  │
  ├─ GitHub Actions (每期开奖后自动运行)
  │     ├─ fetch_all.py          # 抓取新数据
  │     ├─ predict_operator.py   # 运行预测
  │     ├─ check_results.py      # 对比上次预测
  │     └─ export_web_data.py    # 生成Web数据
  │
  ├─ GitHub Pages (Web展示)
  │     └─ doc/ 或 web/ 目录
  │
  └─ 本地开发 (日常调试)
        └─ python3 scripts/...
```

### GitHub Actions 工作流设计

```yaml
# .github/workflows/predict.yml
# 每次开奖后自动运行（SSQ每周二/四/日，DLT每周一/三/六）

name: Auto Predict
on:
  schedule:
    # SSQ开奖后：周三/五/一 上午9点
    - cron: '0 9 * * 1,3,5'
    # DLT开奖后：周二/四/日 上午9点  
    - cron: '0 9 * * 0,2,4'
  workflow_dispatch:  # 手动触发

jobs:
  predict:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt
      - run: python scripts/fetch_all.py --game ssq
      - run: python scripts/fetch_all.py --game dlt
      - run: python scripts/predict_operator.py --game ssq
      - run: python scripts/predict_operator.py --game dlt
      - run: python scripts/predict_coverage.py --game ssq
      - run: python scripts/predict_coverage.py --game dlt
      - run: python scripts/check_results.py --all
      - run: python scripts/export_web_data.py
      - uses: peaceiris/actions-gh-pages@v3
        with:
          publish_dir: ./web
          github_token: ${{ secrets.GITHUB_TOKEN }}
```

### 数据库同步策略

GitHub Actions 环境下 SQLite 是临时文件，每次运行会重建。

| 策略 | 优点 | 缺点 |
|------|------|------|
| 每次全量抓取 ✅ | 始终最新、不需持久化 | 抓取时间长 |
| Git追踪DB文件 | 持久化历史 | 仓库膨胀 |
| 外部存储(DB/OSS) | 持久化 | 需要额外服务 |

## 结论
采用 **GitHub (代码) + GitHub Pages (Web) + GitHub Actions (定时任务)** 方案。
数据库不持久化到仓库，每次运行全量抓取。
