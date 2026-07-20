"""initial schema"""
from alembic import op
import sqlalchemy as sa
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # A aplicação usa db.create_all no seed para demonstração.
    # Em produção, gere a versão completa com: flask db migrate && flask db upgrade
    pass

def downgrade():
    pass
