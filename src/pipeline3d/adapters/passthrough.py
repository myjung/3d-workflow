"""입력을 그대로 넘기는 어댑터. 단계를 건너뛰거나 러너를 시험할 때 쓴다."""
from pathlib import Path
from typing import Any

from ..stage import STAGE_ORDER, Artifact, register


class Passthrough:
    def run(self, inp: Artifact, workdir: Path, **params: Any) -> Artifact:
        return inp


for _s in STAGE_ORDER:
    register(_s, "passthrough")(Passthrough)
