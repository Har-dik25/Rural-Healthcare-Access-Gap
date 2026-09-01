import pytest
from sqlalchemy import create_engine
import yaml
import os
from pathlib import Path

# Load config
with open("config.yaml") as f:
    CONFIG = yaml.safe_load(f)

DB_PATH = Path("data/rhagm.db")

@pytest.fixture(scope="session")
def engine():
    """Create SQLAlchemy engine for tests"""
    if DB_PATH.exists():
        return create_engine(f"sqlite:///{DB_PATH.as_posix()}")
    db_cfg = CONFIG['database']
    return create_engine(f"postgresql://{db_cfg['user']}:{db_cfg['password']}@{db_cfg['host']}:{db_cfg['port']}/{db_cfg['name']}")


@pytest.fixture(scope="session")
def conn(engine):
    """Create database connection"""
    connection = engine.connect()
    yield connection
    connection.close()


def pytest_configure(config):
    """Pytest configuration"""
    config.addinivalue_line(
        "markers", "db: marks tests as requiring database access"
    )
    config.addinivalue_line(
        "markers", "slow: marks tests as slow running"
    )