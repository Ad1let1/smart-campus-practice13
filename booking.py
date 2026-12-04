"""
Smart Campus Room Availability Checker — core logic.

Provides `evaluate_booking`, which returns a structured `BookingResult` with
availability status, machine-readable reason code, and human-readable feedback,
and `can_book`, a pure boolean predicate that preserves backward compatibility
without mutating any data.
"""

from typing import NamedTuple

# Domain constants (AC1, AC2)
DAY_START: int = 0
DAY_END: int = 1440
MAX_DURATION: int = 120


class BookingResult(NamedTuple):
    """Structured outcome of a room availability check (AC5, AC6)."""

    is_available: bool
    code: str
    message: str


def _is_strict_int(value: object) -> bool:
    """Return True iff `value` is an int and NOT a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def format_minutes(minutes: int) -> str:
    """Format minutes after midnight (0-1440) as 'HH:MM'."""
    hours, mins = divmod(minutes, 60)
    return f"{hours:02d}:{mins:02d}"


def parse_hhmm(value: str) -> int | None:
    """Parse an 'HH:MM' string into integer minutes (0-1440), or None if invalid."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    parts = text.split(":")
    if len(parts) != 2:
        return None
    h_str, m_str = parts
    if not (1 <= len(h_str) <= 2 and len(m_str) == 2):
        return None
    if not (h_str.isascii() and h_str.isdigit() and m_str.isascii() and m_str.isdigit()):
        return None
    hours = int(h_str)
    mins = int(m_str)
    if hours == 24 and mins == 0:
        return DAY_END
    if 0 <= hours <= 23 and 0 <= mins <= 59:
        return hours * 60 + mins
    return None


def _validate_existing_bookings(existing: object) -> list[tuple[int, int]] | None:
    """Return a validated copy of `existing` intervals or None if malformed.

    Never mutates the caller-provided `existing` container.
    """
    if existing is None or isinstance(existing, (str, bytes, dict)):
        return None
    try:
        raw_intervals = list(existing)  # type: ignore[arg-type]
    except TypeError:
        return None

    validated: list[tuple[int, int]] = []
    for interval in raw_intervals:
        if not isinstance(interval, (tuple, list)) or len(interval) != 2:
            return None
        booked_start, booked_end = interval
        if not (_is_strict_int(booked_start) and _is_strict_int(booked_end)):
            return None
        if booked_start < DAY_START or booked_end > DAY_END or booked_start >= booked_end:
            return None
        validated.append((booked_start, booked_end))
    return validated


def evaluate_booking(
    start: int,
    end: int,
    now: int,
    blocked: bool,
    existing: list[tuple[int, int]],
) -> BookingResult:
    """Evaluate a booking request and return a detailed `BookingResult`.

    Parameters
    ----------
    start : int
        Requested start time in minutes after midnight (0-1439).
    end : int
        Requested end time in minutes after midnight (1-1440).
    now : int
        Current time in minutes after midnight (0-1440).
    blocked : bool
        True if the room is entirely blocked (maintenance, closure, etc.).
    existing : list[tuple[int, int]]
        Already-booked intervals for this room.  Each tuple (s, e) must satisfy
        0 <= s < e <= 1440.  The list is NOT mutated.

    Returns
    -------
    BookingResult
        NamedTuple(is_available, code, message) describing the verdict and
        user-friendly validation feedback (AC5, AC6).
    """

    # ------------------------------------------------------------------
    # AC1 – candidate times and `now` must be strict integers (reject bools/floats/etc.)
    # ------------------------------------------------------------------
    if not (_is_strict_int(start) and _is_strict_int(end)):
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message="Unavailable: Start and end times must be integer minutes.",
        )

    if not _is_strict_int(now):
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message="Unavailable: Current time (now) must be an integer minute value.",
        )

    # ------------------------------------------------------------------
    # AC1 – valid day bounds and ordering: 0 <= start < end <= 1440, 0 <= now <= 1440
    # ------------------------------------------------------------------
    if start < DAY_START or end > DAY_END or now < DAY_START or now > DAY_END:
        return BookingResult(
            is_available=False,
            code="OUT_OF_BOUNDS",
            message=(
                f"Unavailable: Times must fall within the day "
                f"({DAY_START}..{DAY_END} minutes / 00:00–24:00)."
            ),
        )

    if start >= end:
        return BookingResult(
            is_available=False,
            code="INVALID_ORDER",
            message="Unavailable: Start time must be strictly earlier than end time.",
        )

    # ------------------------------------------------------------------
    # AC1 – start must be strictly after "now"
    # ------------------------------------------------------------------
    if start <= now:
        return BookingResult(
            is_available=False,
            code="NOT_AFTER_NOW",
            message=(
                f"Unavailable: Start time ({format_minutes(start)}) must be "
                f"strictly after the current time ({format_minutes(now)})."
            ),
        )

    # ------------------------------------------------------------------
    # AC2 – duration must not exceed 120 minutes (exactly 120 is OK)
    # ------------------------------------------------------------------
    duration = end - start
    if duration > MAX_DURATION:
        return BookingResult(
            is_available=False,
            code="DURATION_EXCEEDED",
            message=(
                f"Invalid input: Requested duration ({duration} min) exceeds "
                f"the {MAX_DURATION}-minute maximum. Please choose a duration "
                f"between 1 and {MAX_DURATION} minutes."
            ),
        )

    # ------------------------------------------------------------------
    # AC3 – blocked rooms are always unavailable
    # ------------------------------------------------------------------
    if blocked:
        return BookingResult(
            is_available=False,
            code="ROOM_BLOCKED",
            message="Unavailable: The selected room is currently blocked.",
        )

    # ------------------------------------------------------------------
    # AC4 – validate existing intervals and reject overlap
    #        Two intervals overlap iff:  a.start < b.end AND b.start < a.end
    #        Touching at an endpoint is NOT an overlap.
    # AC5 – we iterate without mutating `existing`.
    # ------------------------------------------------------------------
    validated_existing = _validate_existing_bookings(existing)
    if validated_existing is None:
        return BookingResult(
            is_available=False,
            code="INVALID_EXISTING_BOOKINGS",
            message=(
                "Unavailable: Existing bookings must be valid (start, end) "
                f"integer intervals within {DAY_START}..{DAY_END}."
            ),
        )

    for booked_start, booked_end in validated_existing:
        if start < booked_end and booked_start < end:
            return BookingResult(
                is_available=False,
                code="OVERLAP",
                message=(
                    f"Unavailable: Requested slot "
                    f"({format_minutes(start)}–{format_minutes(end)}) overlaps "
                    f"with existing booking "
                    f"({format_minutes(booked_start)}–{format_minutes(booked_end)})."
                ),
            )

    # All checks passed — the room is available.
    return BookingResult(
        is_available=True,
        code="AVAILABLE",
        message=(
            f"Available: Slot {format_minutes(start)}–{format_minutes(end)} "
            f"({duration} min) is open for booking."
        ),
    )


def can_book(start: int, end: int, now: int, blocked: bool,
             existing: list[tuple[int, int]]) -> bool:
    """Determine whether a room can be booked for the interval [start, end).

    Parameters
    ----------
    start : int
        Requested start time in minutes after midnight (0-1439).
    end : int
        Requested end time in minutes after midnight (1-1440).
    now : int
        Current time in minutes after midnight (0-1439).  Assumed valid.
    blocked : bool
        True if the room is entirely blocked (maintenance, closure, etc.).
    existing : list[tuple[int, int]]
        Already-booked intervals for this room.  Each tuple (s, e) satisfies
        0 <= s < e <= 1440.  The list is NOT mutated.

    Returns
    -------
    bool
        True  → room is available for the requested slot.
        False → room is unavailable (validation failure or conflict).
    """
    return evaluate_booking(start, end, now, blocked, existing).is_available


def evaluate_booking_by_duration(
    start: int | str,
    duration: int,
    now: int | str = 480,
    blocked: bool = False,
    existing: list[tuple[int, int]] | tuple[tuple[int, int], ...] = (),
) -> BookingResult:
    """Evaluate a booking request given `start` ('HH:MM' or minutes) and `duration` (minutes)."""
    if not isinstance(blocked, bool):
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message="Invalid input: Room blocked status must be true or false.",
        )

    if isinstance(now, str):
        now_mins = parse_hhmm(now)
        if now_mins is None:
            return BookingResult(
                is_available=False,
                code="INVALID_TIME_FORMAT",
                message="Invalid input: Current time (now) must be in HH:MM format (00:00–24:00).",
            )
    elif _is_strict_int(now):
        now_mins = now
    else:
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message="Unavailable: Current time (now) must be an integer minute value.",
        )

    if now_mins < DAY_START or now_mins > DAY_END:
        return BookingResult(
            is_available=False,
            code="OUT_OF_BOUNDS",
            message=(
                f"Unavailable: Current time must fall within {DAY_START}..{DAY_END} "
                "minutes (00:00–24:00)."
            ),
        )

    if isinstance(start, str):
        start_mins = parse_hhmm(start)
        if start_mins is None:
            return BookingResult(
                is_available=False,
                code="INVALID_TIME_FORMAT",
                message="Invalid input: Start time must be in HH:MM format (00:00–23:59).",
            )
    elif _is_strict_int(start):
        start_mins = start
    else:
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message="Invalid input: Start time must be an integer minute value or HH:MM time string.",
        )

    if start_mins < DAY_START or start_mins >= DAY_END:
        return BookingResult(
            is_available=False,
            code="OUT_OF_BOUNDS",
            message="Invalid input: Start time must fall within the day (00:00–23:59).",
        )

    if not _is_strict_int(duration):
        return BookingResult(
            is_available=False,
            code="INVALID_TYPE",
            message=f"Invalid input: Duration must be a whole number of minutes (1–{MAX_DURATION}).",
        )

    if duration <= 0:
        return BookingResult(
            is_available=False,
            code="INVALID_DURATION",
            message=(
                f"Invalid input: Duration ({duration} min) must be greater than "
                f"0 minutes (1–{MAX_DURATION} min)."
            ),
        )

    if duration > MAX_DURATION:
        return BookingResult(
            is_available=False,
            code="DURATION_EXCEEDED",
            message=(
                f"Invalid input: Requested duration ({duration} min) exceeds "
                f"the {MAX_DURATION}-minute maximum. Please choose a duration "
                f"between 1 and {MAX_DURATION} minutes."
            ),
        )

    end_mins = start_mins + duration
    if end_mins > DAY_END:
        return BookingResult(
            is_available=False,
            code="OUT_OF_BOUNDS",
            message=(
                f"Invalid input: Requested slot ({format_minutes(start_mins)} + "
                f"{duration} min) extends past 24:00."
            ),
        )

    return evaluate_booking(start_mins, end_mins, now_mins, blocked, list(existing) if isinstance(existing, tuple) else existing)


def can_book_by_duration(
    start: int | str,
    duration: int,
    now: int | str = 480,
    blocked: bool = False,
    existing: list[tuple[int, int]] | tuple[tuple[int, int], ...] = (),
) -> bool:
    """Return True iff `evaluate_booking_by_duration` reports the slot is available."""
    return evaluate_booking_by_duration(start, duration, now, blocked, existing).is_available
