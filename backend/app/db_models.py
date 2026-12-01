"""Import every module's models so Alembic and tests see the full metadata."""

from app.modules.audit_logs import models as audit_logs_models  # noqa: F401
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.catalog import models as catalog_models  # noqa: F401
from app.modules.listings import models as listings_models  # noqa: F401
from app.modules.organizations import models as organizations_models  # noqa: F401
from app.modules.sources import models as sources_models  # noqa: F401
from app.modules.subscriptions import models as subscriptions_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401
from app.shared.models import Base

metadata = Base.metadata
