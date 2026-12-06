import logging

import pytest

from markov_lab.core.document import Document
from markov_lab.services import AppService
from markov_lab.storage.database import Storage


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
    logger = logging.getLogger("markov_lab")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
