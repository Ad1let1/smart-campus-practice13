"""
Smart Campus Room Availability Checker — Filtering & Query Service.

Filters the fictional room catalog by requested capacity and required equipment,
and evaluates time-slot availability by delegating all time-window, 120-minute
duration, blocked-room, and overlap rules to `evaluate_booking` in `booking.py`.
"""

from typing import Iterable, NamedTuple, Protocol

from booking import (
    BookingResult,
    _is_strict_int,
    evaluate_booking,
    evaluate_booking_by_duration,
)
from rooms_data import ROOMS, Room


class RoomEvaluation(NamedTuple):
    """Pairs an immutable `Room` record with its `BookingResult` for a query."""

    room: Room
    result: BookingResult


class RoomCriterion(Protocol):
    """Strategy interface for evaluating a single room eligibility rule."""

    def __call__(self, room: Room) -> BookingResult | None:
        """Return None if `room` satisfies the criterion, or a failure `BookingResult`."""


def _normalize_tokens(items: Iterable[str] | None) -> set[str]:
    """Normalize non-empty string tokens to stripped lowercase values."""
    if not items:
        return set()
    return {item.strip().lower() for item in items if item and item.strip()}


def missing_equipment(
    room_equipment: Iterable[str],
    required_equipment: Iterable[str] | None,
) -> list[str]:
    """Return sorted list of required equipment items missing from `room_equipment`."""
    required_set = _normalize_tokens(required_equipment)
    if not required_set:
        return []
    available_set = _normalize_tokens(room_equipment)
    return sorted(required_set - available_set)


def has_required_equipment(
    room_equipment: Iterable[str],
    required_equipment: Iterable[str] | None,
) -> bool:
    """Return True if `room_equipment` contains every item in `required_equipment` (case-insensitive)."""
    return not missing_equipment(room_equipment, required_equipment)


def _capacity_criterion(min_capacity: int) -> RoomCriterion:
    """Build a criterion validating positive integer `min_capacity` and room capacity."""

    def check(room: Room) -> BookingResult | None:
        if not _is_strict_int(min_capacity) or min_capacity < 1:
            return BookingResult(
                is_available=False,
                code="INVALID_CAPACITY",
                message="Unavailable: Requested capacity must be a positive integer.",
            )
        if room.capacity < min_capacity:
            return BookingResult(
                is_available=False,
                code="INSUFFICIENT_CAPACITY",
                message=(
                    f"Unavailable: Room capacity ({room.capacity}) is below "
                    f"requested capacity ({min_capacity})."
                ),
            )
        return None

    return check


def _equipment_criterion(required_equipment: Iterable[str]) -> RoomCriterion:
    """Build a criterion verifying that a room provides all required equipment."""
    required_tokens = tuple(sorted(_normalize_tokens(required_equipment)))

    def check(room: Room) -> BookingResult | None:
        missing = missing_equipment(room.equipment, required_tokens)
        if missing:
            return BookingResult(
                is_available=False,
                code="MISSING_EQUIPMENT",
                message=(
                    f"Unavailable: Room is missing required equipment: "
                    f"{', '.join(missing)}."
                ),
            )
        return None

    return check


def _unblocked_criterion() -> RoomCriterion:
    """Build a criterion excluding rooms marked as blocked."""

    def check(room: Room) -> BookingResult | None:
        if room.blocked:
            return BookingResult(
                is_available=False,
                code="ROOM_BLOCKED",
                message="Unavailable: The selected room is currently blocked.",
            )
        return None

    return check


def _building_criterion(building_norm: str) -> RoomCriterion:
    """Build a criterion matching rooms in the specified normalized building name."""

    def check(room: Room) -> BookingResult | None:
        if room.building.lower() != building_norm:
            return BookingResult(
                is_available=False,
                code="BUILDING_MISMATCH",
                message=f"Unavailable: Room is not in building '{building_norm}'.",
            )
        return None

    return check


def _search_query_criterion(query_norm: str) -> RoomCriterion:
    """Build a criterion matching `query_norm` against room ID, name, or building."""

    def check(room: Room) -> BookingResult | None:
        if (
            query_norm not in room.room_id.lower()
            and query_norm not in room.name.lower()
            and query_norm not in room.building.lower()
        ):
            return BookingResult(
                is_available=False,
                code="QUERY_MISMATCH",
                message=f"Unavailable: Room does not match search query '{query_norm}'.",
            )
        return None

    return check


def _build_room_criteria(
    *,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
    include_blocked: bool = True,
    building: str | None = None,
    search_query: str | None = None,
) -> list[RoomCriterion]:
    """Assemble active `RoomCriterion` strategies for evaluation or filtering."""
    criteria: list[RoomCriterion] = []
    if not include_blocked:
        criteria.append(_unblocked_criterion())
    if min_capacity is not None:
        criteria.append(_capacity_criterion(min_capacity))
    if required_equipment:
        criteria.append(_equipment_criterion(required_equipment))
    building_norm = building.strip().lower() if building else ""
    if building_norm:
        criteria.append(_building_criterion(building_norm))
    query_norm = search_query.strip().lower() if search_query else ""
    if query_norm:
        criteria.append(_search_query_criterion(query_norm))
    return criteria


def evaluate_room(
    room: Room,
    start: int,
    end: int,
    now: int,
    *,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
) -> RoomEvaluation:
    """Evaluate a single `Room` against time-slot rules AND optional capacity/equipment criteria.

    1. Delegates AC1-AC5 checks (including blocked status, 120-min max duration,
       and overlap validation) to `evaluate_booking` so blocked rooms and invalid
       time windows are always rejected first without duplicating rule logic.
    2. Applies composable `RoomCriterion` strategies for `min_capacity` and
       `required_equipment` if provided.
    """
    # Delegate time, duration (<= 120m), blocked status, and overlap rules to booking.py
    booking_result = evaluate_booking(
        start=start,
        end=end,
        now=now,
        blocked=room.blocked,
        existing=list(room.existing),
    )
    if not booking_result.is_available:
        return RoomEvaluation(room=room, result=booking_result)

    for criterion in _build_room_criteria(
        min_capacity=min_capacity,
        required_equipment=required_equipment,
    ):
        failure = criterion(room)
        if failure is not None:
            return RoomEvaluation(room=room, result=failure)

    return RoomEvaluation(room=room, result=booking_result)


def evaluate_room_by_duration(
    room: Room,
    start: int | str,
    duration: int,
    now: int | str = 480,
    *,
    blocked_override: bool | None = None,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
) -> RoomEvaluation:
    """Evaluate a `Room` using `start` + `duration` and optional `blocked_override`."""
    effective_room = (
        room._replace(blocked=blocked_override)
        if blocked_override is not None
        else room
    )
    booking_result = evaluate_booking_by_duration(
        start=start,
        duration=duration,
        now=now,
        blocked=effective_room.blocked,
        existing=effective_room.existing,
    )
    if not booking_result.is_available:
        return RoomEvaluation(room=effective_room, result=booking_result)

    for criterion in _build_room_criteria(
        min_capacity=min_capacity,
        required_equipment=required_equipment,
    ):
        failure = criterion(effective_room)
        if failure is not None:
            return RoomEvaluation(room=effective_room, result=failure)

    return RoomEvaluation(room=effective_room, result=booking_result)


def filter_rooms(
    rooms: Iterable[Room] = ROOMS,
    *,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
    include_blocked: bool = False,
    building: str | None = None,
    search_query: str | None = None,
) -> list[Room]:
    """Filter rooms by requested capacity, required equipment, and metadata.

    By default (`include_blocked=False`), blocked rooms are excluded so that
    a blocked room is never reported as available (AC3).
    """
    criteria = _build_room_criteria(
        min_capacity=min_capacity,
        required_equipment=required_equipment,
        include_blocked=include_blocked,
        building=building,
        search_query=search_query,
    )
    return [
        room
        for room in rooms
        if all(criterion(room) is None for criterion in criteria)
    ]


def filter_rooms_by_availability(
    start: int,
    end: int,
    now: int,
    rooms: Iterable[Room] = ROOMS,
    *,
    only_available: bool = False,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
    building: str | None = None,
) -> list[RoomEvaluation]:
    """Evaluate rooms for `[start, end)` with capacity/equipment filters.

    When `only_available=True`, returns only rooms whose `BookingResult.is_available`
    is True (guaranteeing blocked rooms, overlapping slots, >120m durations, and
    capacity/equipment mismatches are excluded).
    """
    candidate_rooms = filter_rooms(
        rooms,
        building=building,
        include_blocked=True,
    )
    evaluations = [
        evaluate_room(
            room,
            start,
            end,
            now,
            min_capacity=min_capacity,
            required_equipment=required_equipment,
        )
        for room in candidate_rooms
    ]
    if only_available:
        return [ev for ev in evaluations if not ev.room.blocked and ev.result.is_available]
    return evaluations


def find_available_rooms(
    start: int,
    end: int,
    now: int,
    *,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
    rooms: Iterable[Room] = ROOMS,
) -> list[Room]:
    """Return all unblocked rooms matching capacity, equipment, and time-slot rules (AC1–AC5)."""
    evaluations = filter_rooms_by_availability(
        start=start,
        end=end,
        now=now,
        rooms=rooms,
        only_available=True,
        min_capacity=min_capacity,
        required_equipment=required_equipment,
    )
    return [ev.room for ev in evaluations]
