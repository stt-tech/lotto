"""统一彩票分析预测系统 · 配置文件"""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
ANALYSIS_OUTPUT_DIR = ROOT_DIR / "analysis_output"

for d in [DATA_DIR, ANALYSIS_OUTPUT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

GAME_CONFIGS = {
    'ssq': {
        'name': '双色球',
        'main_count': 6,
        'main_range': range(1, 34),      # 1-33
        'sub_count': 1,
        'sub_range': range(1, 17),        # 1-16
        'big_threshold': 17,
        'zones': {
            'small':  (1, 11),
            'medium': (12, 22),
            'large':  (23, 33),
        },
        'total_combinations': 17721088,   # C(33,6)×16
        'db_path': str(DATA_DIR / 'ssq.db'),
        'url_500': 'https://datachart.500.com/ssq/history/newinc/history.php?start=03001&end=99999',
        'encoding_500': 'gbk',
        'fetch_cols': {
            'draw_num': 0,
            'main': [1, 2, 3, 4, 5, 6],
            'sub': [7],
            'extra_sub_cols': 0,
            'pool': 9,
            'first_count': 10,
            'first_amount': 11,
            'second_count': 12,
            'second_amount': 13,
            'sales': 14,
            'date': 15,
        },
        'draw_num_prefix': '20',
        'opi': {
            'lucky_numbers': (6, 8, 9, 16, 18, 26, 28),
            'big_bonus_range': range(32, 34),  # 32-33
            'big_bonus_score': 20,
        },
        'statistical': {
            'hot_top_n': 12,
            'cold_top_n': 12,
            'weighted_top_n': 15,
            'pattern_top_n': 15,
            'pattern_odds_range': (2, 3, 4),
            'pattern_bigs_range': (2, 3, 4),
            'pattern_sum_range': (80, 130),
        },
    },
    'dlt': {
        'name': '大乐透',
        'main_count': 5,
        'main_range': range(1, 36),       # 1-35
        'sub_count': 2,
        'sub_range': range(1, 13),        # 1-12
        'big_threshold': 18,
        'zones': {
            'small':  (1, 12),
            'medium': (13, 23),
            'large':  (24, 35),
        },
        'total_combinations': 21425712,   # C(35,5)×C(12,2)
        'db_path': str(DATA_DIR / 'dlt.db'),
        'url_500': 'https://datachart.500.com/dlt/history/newinc/history.php?start=07001&end=99999',
        'encoding_500': 'gbk',
        'fetch_cols': {
            'draw_num': 0,
            'main': [1, 2, 3, 4, 5],
            'sub': [6, 7],
            'extra_sub_cols': 0,
            'pool': 8,
            'first_count': 9,
            'first_amount': 10,
            'second_count': 11,
            'second_amount': 12,
            'sales': 13,
            'date': 14,
        },
        'draw_num_prefix': '20',
        'opi': {
            'lucky_numbers': (6, 8, 9, 16, 18, 26, 28),
            'big_bonus_range': range(32, 36),  # 32-35
            'big_bonus_score': 20,
        },
        'statistical': {
            'hot_top_n': 10,
            'cold_top_n': 10,
            'weighted_top_n': 12,
            'pattern_top_n': 12,
            'pattern_odds_range': (2, 3),
            'pattern_bigs_range': (2, 3),
            'pattern_sum_range': (65, 140),
        },
    },
}

DEFAULT_GAME = 'ssq'

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

REQUEST_TIMEOUT = 30
HOT_THRESHOLD = 0.15
COLD_THRESHOLD = 0.05
RECENT_WINDOWS = [50, 100]


def get_game_config(game: str = None):
    """获取指定游戏的配置"""
    if game is None:
        game = DEFAULT_GAME
    return GAME_CONFIGS[game]
