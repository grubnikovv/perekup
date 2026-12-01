"""ГИС Торги (torgi.gov.ru) — открытые данные о торгах, включая реализацию арестованного имущества.

Public JSON API of the new torgi.gov.ru. Lots are free text, so make/model/year/VIN are taken from the
lot characteristics when present, otherwise from the title/description by the catalog normalizer
(lots that are not passenger cars are skipped by the pipeline's normalization step).

Status: written against the public API description; torgi.gov.ru is not reachable from the
development cloud (likely geo-restricted), so this adapter must be verified from a server in Russia
before enabling (SOURCE_TORGI_ENABLED=true). See docs/INTEGRATIONS.md.
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.config import get_settings
from app.modules.sources.adapters.base import SourceAdapter
from app.modules.sources.contract import RawListing
from app.modules.sources.models import SourceType

logger = logging.getLogger(__name__)

LOT_URL = "https://torgi.gov.ru/new/public/lots/lot/{id}"
_VIN = re.compile(r"\b([A-HJ-NPR-Z0-9]{17})\b")
_YEAR = re.compile(r"(?:(?:год[а-я ]*выпуска|г\.?в\.?)[^0-9]{0,15})?\b(19[89]\d|20[0-4]\d)\b", re.IGNORECASE)
_MILEAGE = re.compile(r"пробег[^0-9]{0,15}([\d\s]{3,9})", re.IGNORECASE)


def _dec(value: Any) -> Decimal | None:
    try:
        d = Decimal(str(value).replace(" ", "").replace(",", "."))
        return d if d > 0 else None
    except (InvalidOperation, ValueError):
        return None


def _characteristics(lot: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for ch in lot.get("characteristics") or []:
        name = str(ch.get("name") or ch.get("code") or "").strip().lower()
        value = ch.get("characteristicValue")
        if isinstance(value, dict):
            value = value.get("name") or value.get("value")
        if name and value not in (None, ""):
            out[name] = str(value)
    return out


def parse_lot(lot: dict[str, Any]) -> RawListing | None:
    """Map one lot card to the common contract. Returns None when the lot has no usable price."""
    lot_id = str(lot.get("id") or "")
    price = _dec(lot.get("priceMin") or lot.get("priceFin") or lot.get("startPrice"))
    if not lot_id or price is None:
        return None
    title = str(lot.get("lotName") or "").strip()
    description = str(lot.get("lotDescription") or "").strip()
    chars = _characteristics(lot)
    text = " ".join([title, description, *chars.values()])

    def char(*names: str) -> str | None:
        for n in names:
            for k, v in chars.items():
                if n in k:
                    return v
        return None

    year_raw = char("год выпуска", "год изготовления")
    year_match = _YEAR.search(year_raw or text)
    mileage_raw = char("пробег")
    mileage_match = re.search(r"\d[\d\s]*", mileage_raw) if mileage_raw else _MILEAGE.search(text)
    vin_raw = char("vin", "идентификационный номер")
    vin_match = _VIN.search((vin_raw or text).upper())
    published = lot.get("firstVersionPublicationDate") or lot.get("noticeFirstVersionPublicationDate")

    return RawListing(
        external_id=lot_id,
        source_url=LOT_URL.format(id=lot_id),
        title=(char("марка", "модель") and f"{char('марка') or ''} {char('модель') or ''}".strip()) or title[:300],
        make=char("марка"),
        model=char("модель"),
        year=int(year_match.group(1)) if year_match else None,
        mileage=int(re.sub(r"\D", "", mileage_match.group(0))) if mileage_match else None,
        price=price,
        vat_included=None,
        vin=vin_match.group(1) if vin_match else None,
        region=str(lot.get("subjectRFName") or "") or None,
        city=None,
        description=description[:20_000] or None,
        seller_type="auction",
        seller_id=str(lot.get("biddOrgId") or lot.get("organizerId") or "") or None,
        condition_status="unknown",
        photos=[str(i.get("url") or i) for i in (lot.get("lotImages") or []) if i][:20],
        published_at=datetime.fromisoformat(published.replace("Z", "+00:00")) if published else None,
        status="active",
        extra={
            "kind": "auction",
            "bidd_type": lot.get("biddType", {}).get("code")
            if isinstance(lot.get("biddType"), dict)
            else lot.get("biddType"),
            "bidd_start": lot.get("biddStartTime"),
            "bidd_end": lot.get("biddEndTime"),
            "deposit": lot.get("deposit"),
            "notice": lot.get("noticeNumber"),
            "lot_number": lot.get("lotNumber"),
            "subject_rf_code": lot.get("subjectRFCode"),
        },
    )


class TorgiGovAdapter(SourceAdapter):
    key = "torgi_gov"
    name = "ГИС Торги (torgi.gov.ru)"
    source_type = SourceType.GOV_REGISTRY
    default_interval_sec = 3 * 3600
    page_size = 50
    max_pages = 40
    request_pause_sec = 1.0  # be polite: ≤ 1 request per second

    def is_configured(self) -> bool:
        return get_settings().source_torgi_enabled

    async def fetch(self, since: datetime | None) -> AsyncIterator[RawListing]:
        s = get_settings()
        params: dict[str, Any] = {
            "size": self.page_size,
            "sort": "firstVersionPublicationDate,desc",
            "lotStatus": "PUBLISHED,APPLICATIONS_SUBMISSION",
            **json.loads(s.source_torgi_params or "{}"),
        }
        async with httpx.AsyncClient(base_url=s.source_torgi_base_url, timeout=30) as client:
            for page in range(self.max_pages):
                r = await client.get("/new/api/public/lotcards/search", params={**params, "page": page})
                r.raise_for_status()
                data = r.json()
                lots = data.get("content") or []
                for lot in lots:
                    item = parse_lot(lot)
                    if item is None:
                        continue
                    if since and item.published_at and item.published_at < since:
                        return
                    yield item
                if data.get("last", True) or not lots:
                    return
                await asyncio.sleep(self.request_pause_sec)
