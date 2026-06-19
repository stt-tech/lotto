"""抽象抓取器基类"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional


class BaseFetcher(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def fetch_all(self) -> List[Dict]:
        ...

    @abstractmethod
    def fetch_latest(self) -> Optional[Dict]:
        ...

    def parse_record(self, raw: Dict) -> Dict:
        return raw
