from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context
from app import models  # noqa: F401  registra todas as tabelas no metadata
from app.config import get_settings
from app.database import Base

config = context.config

# No Pet Agro instalado, quem cuida do log é o programa (fileConfig desligaria o dele).
if config.config_file_name is not None and not config.attributes.get("manter_log"):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# A URL vem do .env (via pydantic-settings), nunca do alembic.ini.
# `alembic -x db=test upgrade head` aplica no banco de teste.
_settings = get_settings()
_usar_teste = context.get_x_argument(as_dictionary=True).get("db") == "test"
DATABASE_URL = _settings.database_url_test if _usar_teste else _settings.database_url

COMPARAR = {"compare_type": True, "compare_server_default": True}


def run_migrations_offline() -> None:
    """Gera o SQL sem conectar (`alembic upgrade head --sql`)."""
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **COMPARAR,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(DATABASE_URL, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata, **COMPARAR
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
