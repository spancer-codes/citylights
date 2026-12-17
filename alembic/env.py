
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

import sys
import os
from pathlib import Path
from dotenv import load_dotenv


# =========================================================
# Project configuration
# =========================================================

# Add project root to sys.path so imports work
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

# Load local .env.
# On Render, DATABASE_URL comes from Render environment variables.
load_dotenv(BASE_DIR / ".env", override=False)


# =========================================================
# Application imports
# =========================================================

from app import models


# =========================================================
# Alembic configuration
# =========================================================

config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Get database URL from environment
DB_URL = os.getenv("DATABASE_URL")

if not DB_URL:
    raise ValueError(
        "DATABASE_URL is not configured. "
        "Check your .env file or Render environment variables."
    )

# Override the URL from alembic.ini
config.set_main_option(
    "sqlalchemy.url",
    DB_URL.replace("%", "%%")
)

# Register all SQLAlchemy models for autogeneration
target_metadata = models.Base.metadata


# =========================================================
# Offline migrations
# =========================================================

def run_migrations_offline() -> None:
    """Run migrations without creating an Engine."""

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True
    )

    with context.begin_transaction():
        context.run_migrations()


# =========================================================
# Online migrations
# =========================================================

def run_migrations_online() -> None:
    """Run migrations using a database connection."""

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True
        )

        with context.begin_transaction():
            context.run_migrations()


# =========================================================
# Migration execution
# =========================================================

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
