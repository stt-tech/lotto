"""统一号码校验、格式转换工具函数"""

from typing import List, Tuple

from config import get_game_config


def validate_main_balls(balls: List[int], game='ssq') -> bool:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    r = cfg['main_range']
    if len(balls) != mc:
        return False
    if not all(r.start <= b < r.stop for b in balls):
        return False
    if len(set(balls)) != mc:
        return False
    return True


def validate_sub_balls(balls: List[int], game='ssq') -> bool:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    r = cfg['sub_range']
    if len(balls) != sc:
        return False
    if not all(r.start <= b < r.stop for b in balls):
        return False
    if len(set(balls)) != sc:
        return False
    return True


def sort_main_balls(balls: List[int]) -> List[int]:
    return sorted(balls)


def sort_sub_balls(balls: List[int]) -> List[int]:
    return sorted(balls)


def parse_draw_num(draw_num: str) -> Tuple[int, int]:
    year = int(draw_num[:4])
    seq = int(draw_num[4:])
    return year, seq


def format_draw_num(year: int, seq: int) -> str:
    return f"{year}{seq:03d}"


def balls_to_str(main: List[int], sub: List[int]) -> str:
    m = " ".join(f"{b:02d}" for b in main)
    s = " ".join(f"{b:02d}" for b in sub)
    return f"{m} + {s}"


def str_to_balls(s: str, game='ssq') -> Tuple[List[int], List[int]]:
    cfg = get_game_config(game)
    parts = s.replace("+", "").split()
    nums = [int(p) for p in parts]
    mc = cfg['main_count']
    sc = cfg['sub_count']
    return sorted(nums[:mc]), sorted(nums[mc:mc + sc])
