from logging.config import fileConfig
from flask import current_app
from alembic import context
config = context.config
try:
    fileConfig(config.config_file_name) if config.config_file_name else None
except KeyError:
    pass
target_db = current_app.extensions["migrate"].db
target_metadata = target_db.metadata

def run_migrations_offline():
    context.configure(url=str(target_db.engine.url), target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    with target_db.engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()

run_migrations_offline() if context.is_offline_mode() else run_migrations_online()
