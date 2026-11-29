import importlib
import importlib.util
import pkgutil
from types import ModuleType

from fastapi import APIRouter

from app import features


def feature_names() -> list[str]:
    return sorted(
        module.name
        for module in pkgutil.iter_modules(features.__path__, f"{features.__name__}.")
        if module.ispkg
    )


def import_feature_models() -> list[ModuleType]:
    return [
        importlib.import_module(f"{name}.models")
        for name in feature_names()
        if importlib.util.find_spec(f"{name}.models") is not None
    ]


def feature_routers() -> list[APIRouter]:
    routers: list[APIRouter] = []
    for name in feature_names():
        router = getattr(importlib.import_module(name), "router", None)
        if not isinstance(router, APIRouter):
            message = f"{name}/__init__.py must export `router`, an APIRouter"
            raise TypeError(message)
        routers.append(router)
    return routers
