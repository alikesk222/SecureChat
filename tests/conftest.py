"""
Pytest configuration and fixtures
"""

import pytest
import pytest_asyncio
import asyncio
import sys
import os

# Proje kök dizinini path'e ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="session")
def event_loop():
    """Session-scoped event loop for async tests"""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


# pytest-asyncio mode
pytest_plugins = ('pytest_asyncio',)


@pytest.fixture
def sample_message():
    """Sample message for testing"""
    return "Merhaba Dünya! Bu bir test mesajıdır. 🔐"


@pytest.fixture
def sample_username():
    """Sample username for testing"""
    return "test_user"


@pytest.fixture
def sample_room():
    """Sample room name for testing"""
    return "test_room"
