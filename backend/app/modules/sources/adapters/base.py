from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from datetime import datetime

from app.modules.sources.contract import RawListing


class SourceAdapter(ABC):
    """One adapter per source. New sources plug in without touching the pipeline (ТЗ 2.3)."""

    key: str
    name: str
    source_type: str
    is_platform: bool = True
    is_demo: bool = False
    # True when every sync returns the full current stock: listings not returned are marked removed.
    full_snapshot: bool = False
    default_interval_sec: int | None = None

    def is_configured(self) -> bool:
        return True

    @abstractmethod
    def fetch(self, since: datetime | None) -> AsyncIterator[RawListing]:
        """Yield listings. Must respect the source's rate limits and terms of use."""


class PassiveAdapter(SourceAdapter):
    """Sources that never pull data themselves (manual entry, user file import)."""

    is_platform = False

    async def fetch(self, since: datetime | None) -> AsyncIterator[RawListing]:  # pragma: no cover
        return
        yield  # make this an async generator
