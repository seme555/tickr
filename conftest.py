import os
import pytest
import dotenv
from unittest.mock import MagicMock, patch

# Load .env file
dotenv.load_dotenv()
os.environ["DATABASE_URI"] = "sqlite:///models.test.db"

# This gives us pretty error stacktraces
import pretty_errors  # noqa

# Registers fixtures
from tests.fixtures import *  # noqa


# This will create the models database if it doesn't exist
@pytest.fixture(autouse=True, scope="session")
def setup_db():
    from sqlalchemy import create_engine
    from evizent.models import Base
    engine = create_engine(os.environ["DATABASE_URI"])
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

# Define markers for different test types
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: mark a test as a unit test")
    config.addinivalue_line("markers", "workflow: mark a test as a workflow test")
    config.addinivalue_line("markers", "integration_test: mark a test as an integration test")


# Mock fixtures for integration responses
@pytest.fixture
def mock_ticketscom_client():
    """Mock the TicketsComClient for unit and workflow tests"""
    with patch("evizent.integrations.ticketscom.client.TicketsComClient") as mock:
        client_instance = MagicMock()
        mock.return_value = client_instance
        yield client_instance


@pytest.fixture
def mock_skybox_client():
    """Mock the SkyboxClient for unit and workflow tests"""
    with patch("evizent.integrations.skybox.SkyboxClient") as mock:
        client_instance = MagicMock()
        mock.return_value = client_instance
        yield client_instance


@pytest.fixture
def mock_zyte_responses():
    """Mock the zyte.get_responses function for unit and workflow tests"""
    with patch("evizent.integrations.zyte.get_responses") as mock:
        yield mock


@pytest.fixture
def mock_zyte_responses_async():
    """Mock the zyte.get_responses_async function for unit and workflow tests"""
    with patch("evizent.integrations.zyte.get_responses_async") as mock:
        yield mock
