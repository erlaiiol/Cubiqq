from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from api.config import settings
from api.database import Base
from api.models import (  # noqa: F401 — enregistre les tables ORM auprès de Base.metadata
    BlocORM,
    CalculORM,
    CamionORM,
    Utilisateur,
)

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        # `transaction_per_migration=True` : chaque révision de cette exécution `upgrade`
        # s'exécute dans sa propre transaction plutôt que toutes dans une seule — nécessaire
        # depuis que la révision `a3f7c8e1d9b2` (voir
        # [phase 24](../docs/phase/phase-24-multi-tenant-fondations.md)) ajoute une valeur à un
        # type ENUM Postgres réutilisée par une révision suivante dans la même commande
        # `alembic upgrade head` : Postgres interdit d'utiliser une valeur d'ENUM tout juste
        # ajoutée avant qu'elle ne soit committée.
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            transaction_per_migration=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
