import logging

import pytest

from markov.core.document import Document
from markov.services import AppService
from markov.storage.database import Storage


@pytest.fixture
def storage():
    db = Storage(":memory:")
    yield db
    db.close()


@pytest.fixture
def service(storage):
    return AppService(storage, Document())


@pytest.fixture(autouse=True)
def reset_logger():
    yield
    logger = logging.getLogger("markov")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
