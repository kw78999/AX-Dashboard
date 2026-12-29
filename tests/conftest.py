import pytest

from src.analytics import Scope
from src.data_loader import load_demo
from src.data_validator import validate_sales


@pytest.fixture(scope="session")
def demo():
    return validate_sales(load_demo()).data


@pytest.fixture
def scope():
    return Scope("2022-01", "2026-12")
