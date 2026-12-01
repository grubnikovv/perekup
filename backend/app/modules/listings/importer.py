"""CSV / Excel import of a user's own list of cars (ТЗ 2.1, 2.5).

Russian headers and values are understood ("Цена" = "price", "АКПП" = automatic, "2 500 000 ₽" = 2500000).
Each row becomes a private listing of the uploader. Re-uploading the same car updates it (stable id from
VIN, or make/model/year/mileage/city), so price changes land in the price history.
"""

import csv
import hashlib
import io
import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl import Workbook, load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.catalog.public import canon
from app.modules.listings.ingest import ingest
from app.modules.listings.models import ImportJob, Listing
from app.modules.listings.service import Viewer, own_cars_left
from app.modules.sources.public import RawListing, get_source

MAX_ERRORS = 200


class BadFile(AppError):
    status, code, title = 400, "bad_file", "Файл не подходит"


# Template columns: (field, header, example)
COLUMNS: list[tuple[str, str, str]] = [
    ("make", "Марка", "Toyota"),
    ("model", "Модель", "Camry"),
    ("generation", "Поколение", "XV70"),
    ("year", "Год", "2019"),
    ("mileage", "Пробег, км", "85000"),
    ("price", "Цена, ₽", "2450000"),
    ("city", "Город", "Казань"),
    ("vin", "VIN", ""),
    ("frame", "Номер кузова", ""),
    ("transmission", "КПП", "автомат"),
    ("engine_type", "Двигатель", "бензин"),
    ("engine_volume", "Объём, л", "2.5"),
    ("power_hp", "Мощность, л.с.", "181"),
    ("drivetrain", "Привод", "передний"),
    ("body_type", "Кузов", "седан"),
    ("steering_wheel", "Руль", "левый"),
    ("color", "Цвет", "белый"),
    ("owners_count", "Владельцев", "2"),
    ("condition_status", "Состояние", "без повреждений"),
    ("source_url", "Ссылка", ""),
    ("photos", "Фото (ссылки через пробел)", ""),
    ("description", "Описание", ""),
    ("external_id", "Ваш ID", ""),
]

HEADER_ALIASES: dict[str, str] = {}
for _field, _header, _ in COLUMNS:
    HEADER_ALIASES[canon(_header)] = _field
    HEADER_ALIASES[canon(_field)] = _field
HEADER_ALIASES.update(
    {
        canon(k): v
        for k, v in {
            "марка": "make",
            "бренд": "make",
            "brand": "make",
            "модель": "model",
            "поколение": "generation",
            "год выпуска": "year",
            "год": "year",
            "пробег": "mileage",
            "пробег км": "mileage",
            "цена": "price",
            "стоимость": "price",
            "цена руб": "price",
            "город": "city",
            "регион": "region",
            "вин": "vin",
            "кпп": "transmission",
            "коробка": "transmission",
            "коробка передач": "transmission",
            "двигатель": "engine_type",
            "топливо": "engine_type",
            "объем": "engine_volume",
            "объём": "engine_volume",
            "объем двигателя": "engine_volume",
            "мощность": "power_hp",
            "лс": "power_hp",
            "привод": "drivetrain",
            "кузов": "body_type",
            "тип кузова": "body_type",
            "руль": "steering_wheel",
            "цвет": "color",
            "владельцев": "owners_count",
            "владельцы": "owners_count",
            "состояние": "condition_status",
            "ссылка": "source_url",
            "url": "source_url",
            "фото": "photos",
            "описание": "description",
            "id": "external_id",
            "номер": "external_id",
            "кузов номер": "frame",
            "frame": "frame",
        }.items()
    }
)

VALUE_MAPS: dict[str, dict[str, str]] = {
    "transmission": {
        "автомат": "automatic",
        "акпп": "automatic",
        "ат": "automatic",
        "at": "automatic",
        "automatic": "automatic",
        "механика": "manual",
        "мкпп": "manual",
        "мт": "manual",
        "mt": "manual",
        "manual": "manual",
        "робот": "robot",
        "ркпп": "robot",
        "amt": "robot",
        "dsg": "robot",
        "вариатор": "cvt",
        "cvt": "cvt",
    },
    "engine_type": {
        "бензин": "petrol",
        "бензиновый": "petrol",
        "petrol": "petrol",
        "дизель": "diesel",
        "дизельный": "diesel",
        "гибрид": "hybrid",
        "hybrid": "hybrid",
        "электро": "electric",
        "электрический": "electric",
        "газ": "lpg",
        "газбензин": "lpg",
    },
    "drivetrain": {
        "передний": "fwd",
        "fwd": "fwd",
        "задний": "rwd",
        "rwd": "rwd",
        "полный": "awd",
        "4wd": "awd",
        "awd": "awd",
        "4x4": "awd",
    },
    "steering_wheel": {"левый": "left", "left": "left", "правый": "right", "right": "right"},
    "condition_status": {
        "безповреждений": "no_damage",
        "отличное": "no_damage",
        "хорошее": "no_damage",
        "небитый": "no_damage",
        "косметика": "cosmetic",
        "косметическиеповреждения": "cosmetic",
        "битый": "accident",
        "последтп": "accident",
        "дтп": "accident",
        "требуетремонта": "needs_repair",
        "неисправен": "needs_repair",
        "нанеходу": "needs_repair",
    },
    "body_type": {
        "седан": "sedan",
        "хэтчбек": "hatchback",
        "хетчбек": "hatchback",
        "лифтбек": "liftback",
        "универсал": "wagon",
        "внедорожник": "suv",
        "кроссовер": "suv",
        "минивэн": "minivan",
        "купе": "coupe",
        "пикап": "pickup",
        "фургон": "van",
    },
}


def _int(value: str) -> int:
    digits = re.sub(r"[^\d]", "", value)
    if not digits:
        raise ValueError("ожидается число")
    return int(digits)


def _money(value: str) -> Decimal:
    v = re.sub(r"[^\d,.]", "", value).replace(",", ".")
    if v.count(".") > 1:  # "2.450.000"
        v = v.replace(".", "")
    try:
        d = Decimal(v)
    except InvalidOperation as exc:
        raise ValueError("ожидается сумма в рублях") from exc
    if d <= 0:
        raise ValueError("цена должна быть больше нуля")
    return d.quantize(Decimal("0.01"))


def parse_row(values: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field, raw_value in values.items():
        v = raw_value.strip()
        if not v:
            continue
        if field in ("year", "mileage", "power_hp", "owners_count"):
            out[field] = _int(v)
        elif field == "price":
            out[field] = _money(v)
        elif field == "engine_volume":
            out[field] = Decimal(v.replace(",", ".").replace("л", "").strip())
        elif field == "photos":
            out[field] = [u for u in re.split(r"[\s,;]+", v) if u.startswith(("http://", "https://"))]
        elif field in VALUE_MAPS:
            mapped = VALUE_MAPS[field].get(canon(v)) or VALUE_MAPS[field].get(v.lower())
            if mapped is None and field != "body_type":
                raise ValueError(f"непонятное значение «{v}»")
            out[field] = mapped or v.lower()
        else:
            out[field] = v
    return out


def stable_external_id(row: dict[str, Any]) -> str:
    if row.get("external_id"):
        return f"user:{row['external_id']}"[:200]
    if row.get("vin"):
        return f"vin:{canon(str(row['vin']))}"
    key = "|".join(canon(str(row.get(k, ""))) for k in ("make", "model", "year", "mileage", "city"))
    return "auto:" + hashlib.sha256(key.encode()).hexdigest()[:32]


def read_table(filename: str, content: bytes) -> list[dict[str, str]]:
    """Returns rows as {field: text}. Validates the type by content signature, not only by extension."""
    s = get_settings()
    if len(content) > s.import_max_bytes:
        raise BadFile(f"Файл больше {s.import_max_bytes // 1024 // 1024} МБ")
    name = filename.lower()
    if content[:4] == b"PK\x03\x04" and name.endswith((".xlsx", ".xlsm")):
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise BadFile("Не удалось прочитать Excel-файл") from exc
        ws = wb.worksheets[0]
        table = [["" if c is None else str(c) for c in row] for row in ws.iter_rows(values_only=True)]
    elif name.endswith((".csv", ".txt")):
        text = None
        for enc in ("utf-8-sig", "cp1251"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None or "\x00" in text:
            raise BadFile("CSV должен быть текстовым файлом в UTF-8 или Windows-1251")
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t") if text.strip() else csv.excel
        table = list(csv.reader(io.StringIO(text), dialect))
    else:
        raise BadFile("Поддерживаются файлы .xlsx и .csv")
    table = [r for r in table if any(c.strip() for c in r)]
    if len(table) < 2:
        raise BadFile("В файле нет строк с машинами")
    header = [HEADER_ALIASES.get(canon(h)) for h in table[0]]
    if "price" not in header or not ({"make", "model"} <= set(header) or "title" in header):
        raise BadFile("Нужны как минимум колонки «Марка», «Модель» и «Цена». Скачайте шаблон.")
    rows = [{f: (r[i] if i < len(r) else "") for i, f in enumerate(header) if f} for r in table[1:]]
    if len(rows) > s.import_max_rows:
        raise BadFile(f"За один раз можно загрузить до {s.import_max_rows} строк")
    return rows


def template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Машины"
    ws.append([h for _, h, _ in COLUMNS])
    ws.append([e for _, _, e in COLUMNS])
    from openpyxl.utils import get_column_letter

    for i, (_, header, _) in enumerate(COLUMNS, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, len(header) + 2)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def process_import(
    session: AsyncSession, job: ImportJob, rows: list[dict[str, str]], viewer: Viewer
) -> ImportJob:
    source = await get_source(session, "import")
    job.status, job.total_rows = "running", len(rows)
    errors: list[dict[str, Any]] = []
    quota = await own_cars_left(session, viewer)
    for n, values in enumerate(rows, start=2):  # row 1 is the header
        try:
            parsed = parse_row(values)
            parsed["external_id"] = stable_external_id(parsed)
            raw = RawListing.model_validate(parsed)
        except (ValueError, ValidationError) as exc:
            job.failed_count += 1
            if len(errors) < MAX_ERRORS:
                msg = (
                    "; ".join(f"{e['loc'][0] if e.get('loc') else ''}: {e['msg']}" for e in exc.errors())
                    if isinstance(exc, ValidationError)
                    else str(exc)
                )
                errors.append({"row": n, "message": msg.replace("Value error, ", "")})
            continue
        try:
            async with session.begin_nested():
                exists = await session.scalar(
                    select(Listing.id).where(
                        Listing.source_id == source.id,
                        Listing.external_id == raw.external_id,
                        Listing.owner_user_id == viewer.user.id,
                    )
                )
                if exists is None and quota is not None:
                    if quota <= 0:
                        job.skipped_quota += 1
                        continue
                    quota -= 1
                res = await ingest(session, source, raw, owner_user_id=viewer.user.id)
            if res.action == "created":
                job.created_count += 1
            elif res.action == "updated":
                job.updated_count += 1
        except Exception as exc:
            job.failed_count += 1
            if len(errors) < MAX_ERRORS:
                errors.append({"row": n, "message": f"не удалось сохранить: {type(exc).__name__}"})
    job.errors = errors
    job.status = "done"
    job.finished_at = datetime.now(UTC)
    await session.flush()
    return job


def new_job(viewer: Viewer, filename: str) -> ImportJob:
    return ImportJob(id=uuid.uuid4(), user_id=viewer.user.id, filename=filename[:255], status="queued", errors=[])
