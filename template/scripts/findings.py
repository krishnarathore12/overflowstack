from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Finding:
    rule: str
    path: str
    message: str
    line: int = 0

    def shown(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{where} [{self.rule}] {self.message}"


def as_json(findings: list[Finding]) -> str:
    return json.dumps([asdict(finding) for finding in findings])

