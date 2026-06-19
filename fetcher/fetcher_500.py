"""500.com 彩票数据抓取器 — 支持双色球和大乐透"""

import re
from typing import Dict, List, Optional

import requests
from lxml import etree

from config import HEADERS, REQUEST_TIMEOUT, get_game_config
from fetcher.base import BaseFetcher


class Fetcher500(BaseFetcher):
    """500.com 历史数据抓取器（game 参数驱动）"""

    def __init__(self, game='ssq'):
        name = f"500.com-{game.upper()}"
        super().__init__(name)
        self.game = game
        cfg = get_game_config(game)
        self.url = cfg['url_500']
        self.cols = cfg['fetch_cols']
        self.main_count = cfg['main_count']
        self.sub_count = cfg['sub_count']
        self.draw_num_prefix = cfg['draw_num_prefix']
        self._all_parsed: List[Dict] = []

    def _fetch_html(self) -> Optional[str]:
        try:
            resp = requests.get(
                self.url,
                headers={
                    **HEADERS,
                    "Referer": "https://datachart.500.com/",
                },
                timeout=REQUEST_TIMEOUT,
            )
            resp.encoding = "gbk"
            if resp.status_code != 200:
                print(f"[{self.name}] HTTP {resp.status_code}")
                return None
            return resp.text
        except requests.RequestException as e:
            print(f"[{self.name}] 请求失败: {e}")
            return None

    def _td_text(self, td, idx: int) -> str:
        texts = td[idx].xpath(".//text()")
        return "".join(texts).strip() if texts else ""

    def fetch_all(self) -> List[Dict]:
        if self._all_parsed:
            return self._all_parsed

        html = self._fetch_html()
        if not html:
            return []

        records = []
        try:
            tree = etree.HTML(html)
            rows = tree.xpath("//tr")

            expected = len(self.cols['main']) + len(self.cols['sub']) + 8
            for row in rows:
                tds = row.xpath("./td")
                if len(tds) < expected:
                    continue
                record = self._parse_row(tds)
                if record:
                    records.append(record)
        except Exception as e:
            print(f"[{self.name}] 解析失败: {e}")

        print(f"[{self.name}] 成功解析 {len(records)} 期数据")
        self._all_parsed = records
        return records

    def _parse_row(self, tds) -> Optional[Dict]:
        try:
            draw_short = self._td_text(tds, self.cols['draw_num'])
            if not draw_short:
                return None

            if len(draw_short) == 5:
                draw_num = self.draw_num_prefix + draw_short
            elif len(draw_short) == 7:
                draw_num = draw_short
            else:
                return None

            if not re.match(r"^\d{7}$", draw_num):
                return None

            # 主号码
            main = []
            for ci in self.cols['main']:
                val = self._td_text(tds, ci)
                if val:
                    main.append(int(val))
            if len(main) != self.main_count:
                return None
            main.sort()

            # 副号码
            sub = []
            for ci in self.cols['sub']:
                val = self._td_text(tds, ci)
                if val:
                    sub.append(int(val))
            if len(sub) != self.sub_count:
                return None
            sub.sort()

            cfg = get_game_config(self.game)
            if not all(cfg['main_range'].start <= b < cfg['main_range'].stop for b in main):
                return None
            if not all(cfg['sub_range'].start <= b < cfg['sub_range'].stop for b in sub):
                return None

            pool = self._parse_int(self._td_text(tds, self.cols['pool']))
            first_count = self._parse_int(self._td_text(tds, self.cols['first_count']))
            first_amount = self._parse_int(self._td_text(tds, self.cols['first_amount']))
            second_count = self._parse_int(self._td_text(tds, self.cols['second_count']))
            second_amount = self._parse_int(self._td_text(tds, self.cols['second_amount']))
            sales = self._parse_int(self._td_text(tds, self.cols['sales']))
            draw_date = self._td_text(tds, self.cols['date'])

            result = {
                "draw_num": draw_num,
                "draw_date": draw_date,
                "sales": sales,
                "pool": pool,
                "first_prize_count": first_count,
                "first_prize_amount": first_amount,
                "second_prize_count": second_count,
                "second_prize_amount": second_amount,
            }
            for i in range(1, self.main_count + 1):
                result[f"main_{i}"] = main[i - 1]
            # DLT时 main_6 为 NULL
            for i in range(1, self.sub_count + 1):
                result[f"sub_{i}"] = sub[i - 1]
            # SSQ时 sub_2 为 NULL

            return result
        except (ValueError, IndexError, AttributeError):
            return None

    def _parse_int(self, s: str) -> Optional[int]:
        s = s.replace(",", "").strip()
        try:
            return int(s) if s else None
        except (ValueError, TypeError):
            return None

    def fetch_latest(self) -> Optional[Dict]:
        all_data = self.fetch_all()
        return all_data[0] if all_data else None
