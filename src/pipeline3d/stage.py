"""단계 인터페이스와 어댑터 레지스트리.

단계 사이에는 Artifact만 오간다. 어댑터는 모델이나 도구 하나를 감싸며,
설정 파일에서 이름으로 선택되므로 다른 단계의 코드를 바꾸지 않고 교체할 수 있다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

STAGE_ORDER = [
    "input",
    "mesh_gen",
    "retopo",
    "uv",
    "texture",
    "rigging",
    "animation",
    "render",
]


@dataclass
class Artifact:
    """단계 출력물. files는 역할 이름(mesh, image, albedo ...)에서 경로로의 매핑."""

    files: dict[str, Path] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)


class Stage(Protocol):
    def run(self, inp: Artifact, workdir: Path, **params: Any) -> Artifact: ...


_REGISTRY: dict[tuple[str, str], type] = {}


def register(stage: str, name: str):
    if stage not in STAGE_ORDER:
        raise ValueError(f"unknown stage: {stage}")

    def deco(cls: type) -> type:
        _REGISTRY[(stage, name)] = cls
        return cls

    return deco


def get_adapter(stage: str, name: str) -> Stage:
    try:
        return _REGISTRY[(stage, name)]()
    except KeyError:
        known = sorted(n for s, n in _REGISTRY if s == stage)
        raise KeyError(f"no adapter '{name}' for stage '{stage}' (known: {known})") from None
