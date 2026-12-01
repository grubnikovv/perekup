from app.modules.sources.adapters.base import PassiveAdapter
from app.modules.sources.models import SourceType


class ManualAdapter(PassiveAdapter):
    key = "manual"
    name = "Добавлено вручную"
    source_type = SourceType.MANUAL


class FileImportAdapter(PassiveAdapter):
    key = "import"
    name = "Импорт CSV / Excel"
    source_type = SourceType.IMPORT
