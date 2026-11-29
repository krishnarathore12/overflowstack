from typing import Any

import pytest
import schemathesis
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, settings
from schemathesis.schemas import BaseSchema

pytestmark = pytest.mark.db

FUZZ_EXAMPLES_PER_OPERATION = 100


@pytest.fixture
def api_schema(client: TestClient) -> BaseSchema:
    return schemathesis.openapi.from_asgi("/api/openapi.json", client.app)


schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@settings(
    max_examples=FUZZ_EXAMPLES_PER_OPERATION,
    derandomize=True,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_every_operation_conforms_to_the_schema(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate()
