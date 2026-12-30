from functools import lru_cache

from src.settings import Settings


class AppDependencies:
    @staticmethod
    @lru_cache(maxsize=1)
    def settings() -> Settings:
        return Settings()
