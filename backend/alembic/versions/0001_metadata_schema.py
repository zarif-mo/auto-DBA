"""Create the complete Version 1 metadata schema."""

from alembic import op
from app.infrastructure.persistence.models import Base

revision = "0001_metadata_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
