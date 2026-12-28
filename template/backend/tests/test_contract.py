from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.registry import feature_routers


def test_openapi_describes_the_routes_of_every_feature(offline_client: TestClient) -> None:
    described = offline_client.get("/api/openapi.json").json()["paths"]
    served = {
        (f"/api{route.path}", method.lower())
        for router in feature_routers()
        for route in router.routes
        if isinstance(route, APIRoute)
        for method in route.methods or ()
    }

    assert "/api/health" in described
    assert served
    assert served <= {(path, method) for path, methods in described.items() for method in methods}
