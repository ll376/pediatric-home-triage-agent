"""Local, opt-in bridge interface. No real device is enabled in the distribution."""

from typing import Protocol
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .safety import UNITS


class Capabilities(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^hw-[A-Za-z0-9_-]{1,40}$")
    name: str = Field(min_length=1, max_length=80)
    min_month: int = Field(ge=0, lt=156)
    max_exclusive: int = Field(gt=0, le=156)
    types: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_caps(self):
        if self.min_month >= self.max_exclusive or not set(self.types) <= set(UNITS):
            raise ValueError("unsupported capability")
        return self


class Adapter(Protocol):
    capabilities: Capabilities

    def online(self) -> bool: ...
    def verify(self, observation: dict, proof: str) -> bool: ...


class Bridges:
    def __init__(self):
        self.items = {}

    def register(self, bridge: Adapter):
        ident = bridge.capabilities.id
        if ident in self.items:
            raise ValueError("duplicate adapter")
        self.items[ident] = bridge

    def devices(self):
        result = []
        for bridge in self.items.values():
            try:
                connected = bridge.online() is True
            except Exception:
                connected = False
            result.append(
                dict(
                    **bridge.capabilities.model_dump(mode="json"),
                    source="device",
                    connected=connected,
                )
            )
        return result

    def verified(self, reading, proof):
        bridge = self.items.get(reading["device_id"])
        if not bridge or not proof:
            return False
        try:
            return bridge.verify(reading, proof) is True
        except Exception:
            return False


bridges = Bridges()
