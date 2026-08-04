from dataclasses import dataclass, field


@dataclass(frozen=True)
class Improvement:
    category: str
    title: str
    issue: str
    recommendation: str
    priority: str


@dataclass
class ImprovementReport:
    improvements: list[Improvement] = field(default_factory=list)

    @property
    def high_priority(self) -> list[Improvement]:
        return [
            improvement
            for improvement in self.improvements
            if improvement.priority == "High"
        ]

    @property
    def medium_priority(self) -> list[Improvement]:
        return [
            improvement
            for improvement in self.improvements
            if improvement.priority == "Medium"
        ]

    @property
    def low_priority(self) -> list[Improvement]:
        return [
            improvement
            for improvement in self.improvements
            if improvement.priority == "Low"
        ]