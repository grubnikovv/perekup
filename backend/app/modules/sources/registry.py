"""All known adapters. A source row exists in the DB for each; status reflects real configuration."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sources.adapters.base import SourceAdapter
from app.modules.sources.adapters.demo import DemoAdapter
from app.modules.sources.adapters.passive import FileImportAdapter, ManualAdapter
from app.modules.sources.adapters.torgi import TorgiGovAdapter
from app.modules.sources.models import Source, SourceStatus

ADAPTERS: dict[str, SourceAdapter] = {
    a.key: a for a in (ManualAdapter(), FileImportAdapter(), DemoAdapter(), TorgiGovAdapter())
}


def get_adapter(key: str) -> SourceAdapter:
    return ADAPTERS[key]


async def ensure_sources(session: AsyncSession) -> list[Source]:
    """Create/refresh one source row per adapter. Never pretends a source works: unconfigured ones say so."""
    existing = {s.adapter_key: s for s in await session.scalars(select(Source))}
    result = []
    for adapter in ADAPTERS.values():
        src = existing.get(adapter.key)
        if src is None:
            src = Source(adapter_key=adapter.key)
            session.add(src)
        src.name, src.source_type = adapter.name, adapter.source_type
        src.is_demo, src.is_platform = adapter.is_demo, adapter.is_platform
        src.sync_interval_sec = adapter.default_interval_sec
        configured = adapter.is_configured()
        if not configured:
            src.status = SourceStatus.NOT_CONFIGURED
        elif src.status == SourceStatus.NOT_CONFIGURED:
            src.status = SourceStatus.ACTIVE
        result.append(src)
    await session.flush()
    return result


async def get_source(session: AsyncSession, key: str) -> Source:
    src = await session.scalar(select(Source).where(Source.adapter_key == key))
    if src is None:
        await ensure_sources(session)
        src = await session.scalar(select(Source).where(Source.adapter_key == key))
    assert src is not None
    return src
