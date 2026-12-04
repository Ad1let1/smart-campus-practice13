"""
Smart Campus Room Availability Checker — Fictional Room Catalog Data.

Provides a fictional catalog of four Smart Campus rooms, each with an ID,
name, capacity, equipment list, blocked status, and existing bookings (AC3, AC5).
"""

from typing import NamedTuple

# Default simulated current time: 08:00 (480 minutes after midnight)
DEFAULT_NOW: int = 480


class Room(NamedTuple):
    """Immutable representation of a Smart Campus room and its attributes."""

    room_id: str
    name: str
    capacity: int
    equipment: tuple[str, ...]
    blocked: bool
    existing: tuple[tuple[int, int], ...] = ()
    building: str = "Main Campus"


# Fictional catalog of four Smart Campus rooms (AC3: use fictional data only)
ROOMS: tuple[Room, ...] = (
    Room(
        room_id="R-101",
        name="Ada Lovelace Seminar Room",
        capacity=24,
        equipment=("projector", "whiteboard", "hdmi"),
        blocked=False,
        existing=((540, 600), (660, 720), (840, 930)),  # 09:00-10:00, 11:00-12:00, 14:00-15:30
        building="Main Academic Block",
    ),
    Room(
        room_id="R-204",
        name="Alan Turing Lecture Hall",
        capacity=80,
        equipment=("projector", "whiteboard", "microphone", "video_conferencing", "hdmi"),
        blocked=False,
        existing=((600, 720), (780, 840)),  # 10:00-12:00, 13:00-14:00
        building="Main Academic Block",
    ),
    Room(
        room_id="R-110",
        name="Grace Hopper Collaboration Pod",
        capacity=8,
        equipment=("whiteboard", "smart_tv"),
        blocked=False,
        existing=((480, 540),),  # 08:00-09:00
        building="Innovation Hub",
    ),
    Room(
        room_id="R-302",
        name="Margaret Hamilton Robotics Lab",
        capacity=30,
        equipment=("projector", "whiteboard", "robotics_kit", "3d_printer", "hdmi"),
        blocked=True,  # Blocked for maintenance (AC3: never reported as available)
        existing=((600, 660),),
        building="Innovation Hub",
    ),
)


def get_all_rooms() -> list[Room]:
    """Return a fresh list of the four fictional campus rooms without mutating source data."""
    return list(ROOMS)


def get_room_by_id(room_id: str, rooms: tuple[Room, ...] | list[Room] = ROOMS) -> Room | None:
    """Look up a room by its identifier (case-insensitive)."""
    normalized = room_id.strip().upper()
    for room in rooms:
        if room.room_id.upper() == normalized:
            return room
    return None
