"""설정 파일에 적힌 순서대로 단계를 실행한다."""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from . import adapters  # noqa: F401  (레지스트리 등록)
from .stage import STAGE_ORDER, Artifact, get_adapter


def run(config_path: Path, input_path: Path, out_root: Path) -> Artifact:
    cfg = yaml.safe_load(config_path.read_text())
    art = Artifact(files={"input": input_path})
    for stage in STAGE_ORDER:
        spec = cfg.get("stages", {}).get(stage)
        if not spec:
            continue
        workdir = out_root / stage
        workdir.mkdir(parents=True, exist_ok=True)
        print(f"[{stage}] {spec['adapter']}")
        art = get_adapter(stage, spec["adapter"]).run(art, workdir, **spec.get("params", {}))
    return art


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("config", type=Path)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("outputs/run"))
    a = p.parse_args()
    print(run(a.config, a.input, a.out))


if __name__ == "__main__":
    main()
