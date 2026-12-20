from dataclasses import dataclass, field


@dataclass
class Job:
    id: str
    enabled: bool
    source: str
    destination: str
    retention: int | None = None
    pre_hook: str | None = None
    post_hook: str | None = None
    finally_hook: str | None = None
    destination_mountpoint: str | None = None
    destination_uuid: str | None = None

    def __post_init__(self):
        if self.retention is not None and (
            type(self.retention) is not int or self.retention < 1
        ):
            raise ValueError("retention must be a positive integer")
        if (self.destination_mountpoint is None) != (self.destination_uuid is None):
            raise ValueError("destination_mountpoint and destination_uuid must be set together")
        if self.destination_mountpoint is not None:
            if not isinstance(self.destination_mountpoint, str) or not self.destination_mountpoint.startswith("/"):
                raise ValueError("destination_mountpoint must be an absolute path")
            if not isinstance(self.destination_uuid, str) or not self.destination_uuid.strip():
                raise ValueError("destination_uuid must be a non-empty string")
            if ":" in self.destination or not self.destination.startswith("/"):
                raise ValueError("destination mount validation requires an absolute local destination")

    def __str__(self):
        return (
            f"{self.id}: "
            f"{self.source} -> "
            f"{self.id}:"
        )

@dataclass
class Schedule:
    type: str
    time: str
    day: str | None = None


@dataclass
class Group:
    id: str
    enabled: bool
    description: str
    schedule: Schedule
    jobs: list[Job] = field(default_factory=list)

