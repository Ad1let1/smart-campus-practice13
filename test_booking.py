"""
Executable automated test suite for the Smart Campus Room Availability Checker.

Structure:
  1. `TestOriginalRegressionRules` (8 regression tests: R01–R08)
     Verifies original time window, start > now, 120-min vs. 121-min duration boundary,
     touching vs. overlapping intervals, blocked rooms, and non-mutation (AC1–AC5).
  2. `TestCapacityAndEquipmentFilters` (8 new extension tests: E01–E08)
     Verifies the 4-room fictional catalog, exact capacity vs. insufficient capacity
     boundaries (e.g. 24 vs. 25), single/multi equipment matching, missing equipment
     rejection, blocked-room exclusion, and UI feedback rendering (AC3, AC5, AC6).
  3. `TestCanBookBaseline`
     Preserves all original unit tests for backward compatibility.

Run with:
  python3 -m unittest discover -s sis3 -v
  (or inside sis3/): python3 -m unittest test_booking -v
"""

import unittest

from booking import (
    BookingResult,
    can_book,
    can_book_by_duration,
    evaluate_booking,
    evaluate_booking_by_duration,
    format_minutes,
    parse_hhmm,
)
from filtering import (
    evaluate_room,
    evaluate_room_by_duration,
    filter_rooms,
    filter_rooms_by_availability,
    find_available_rooms,
    has_required_equipment,
)
from rooms_data import DEFAULT_NOW, ROOMS, get_all_rooms, get_room_by_id
from ui import (
    format_equipment_list,
    format_existing_schedule,
    format_room_card_text,
    format_verdict_badge,
    render_mobile_html,
)


class TestOriginalRegressionRules(unittest.TestCase):
    """Regression checks (R01–R08) for the original time, duration, overlap, and immutability rules."""

    def setUp(self):
        self.now = 480  # 08:00
        self.existing = [(600, 660), (720, 780)]  # 10:00–11:00, 12:00–13:00

    def test_r01_duration_boundary_120_accepted_vs_121_rejected(self):
        """R01 (AC2 Boundary): Exactly 120 minutes is accepted; 121 minutes is rejected."""
        res_120 = evaluate_booking(780, 900, self.now, False, self.existing)
        self.assertTrue(res_120.is_available)
        self.assertEqual(res_120.code, "AVAILABLE")
        self.assertTrue(can_book(780, 900, self.now, False, self.existing))

        res_121 = evaluate_booking(780, 901, self.now, False, self.existing)
        self.assertFalse(res_121.is_available)
        self.assertEqual(res_121.code, "DURATION_EXCEEDED")
        self.assertFalse(can_book(780, 901, self.now, False, self.existing))

    def test_r02_start_strictly_after_now_boundary(self):
        """R02 (AC1 Boundary): start == now (480) is rejected; start == now + 1 (481) is accepted."""
        res_equal = evaluate_booking(480, 540, self.now, False, [])
        self.assertFalse(res_equal.is_available)
        self.assertEqual(res_equal.code, "NOT_AFTER_NOW")

        res_after = evaluate_booking(481, 540, self.now, False, [])
        self.assertTrue(res_after.is_available)
        self.assertEqual(res_after.code, "AVAILABLE")

    def test_r03_day_bounds_and_invalid_order_rejected(self):
        """R03 (AC1 Boundary): Negative start, end > 1440, and start >= end are rejected."""
        self.assertEqual(evaluate_booking(-1, 60, 0, False, []).code, "OUT_OF_BOUNDS")
        self.assertEqual(evaluate_booking(1380, 1441, self.now, False, []).code, "OUT_OF_BOUNDS")
        self.assertEqual(evaluate_booking(600, 600, self.now, False, []).code, "INVALID_ORDER")
        self.assertEqual(evaluate_booking(650, 600, self.now, False, []).code, "INVALID_ORDER")
        # End-of-day boundary [1320, 1440) is valid
        self.assertTrue(can_book(1320, 1440, self.now, False, []))

    def test_r04_touching_endpoints_allowed_without_overlap(self):
        """R04 (AC4 Boundary): Intervals touching at 600 or 660 do NOT overlap."""
        # Touching before [600, 660) -> [540, 600)
        self.assertTrue(can_book(540, 600, self.now, False, self.existing))
        # Touching both [600, 660) and [720, 780) -> [660, 720)
        self.assertTrue(can_book(660, 720, self.now, False, self.existing))
        # Touching after [720, 780) -> [780, 840)
        self.assertTrue(can_book(780, 840, self.now, False, self.existing))

    def test_r05_one_minute_partial_and_full_overlaps_rejected(self):
        """R05 (AC4 Boundary): 1-minute overlap at start/end, inner overlap, and enclosing overlap are rejected."""
        # Overlaps [600, 660) by 1 minute at start: [540, 601)
        self.assertEqual(evaluate_booking(540, 601, self.now, False, self.existing).code, "OVERLAP")
        # Overlaps [600, 660) by 1 minute at end: [659, 720)
        self.assertEqual(evaluate_booking(659, 720, self.now, False, self.existing).code, "OVERLAP")
        # Inside [600, 660): [610, 650)
        self.assertEqual(evaluate_booking(610, 650, self.now, False, self.existing).code, "OVERLAP")
        # Encloses [600, 660): [590, 670)
        self.assertEqual(evaluate_booking(590, 670, self.now, False, self.existing).code, "OVERLAP")

    def test_r06_blocked_flag_always_rejects_request(self):
        """R06 (AC3): A blocked room is always rejected even for a valid, conflict-free slot."""
        res = evaluate_booking(540, 600, self.now, True, [])
        self.assertFalse(res.is_available)
        self.assertEqual(res.code, "ROOM_BLOCKED")

    def test_r07_existing_bookings_never_mutated(self):
        """R07 (AC5): Neither can_book nor evaluate_booking mutates the input existing list."""
        snapshot = list(self.existing)
        can_book(540, 600, self.now, False, self.existing)
        evaluate_booking(630, 690, self.now, False, self.existing)
        self.assertEqual(self.existing, snapshot)

    def test_r08_non_integer_and_boolean_times_rejected(self):
        """R08 (AC1): Booleans, floats, strings, and None are rejected with INVALID_TYPE."""
        for s, e in [(True, 600), (540, False), (540.5, 600), ("540", 600), (None, 600)]:
            res = evaluate_booking(s, e, self.now, False, [])
            self.assertFalse(res.is_available)
            self.assertEqual(res.code, "INVALID_TYPE")


class TestCapacityAndEquipmentFilters(unittest.TestCase):
    """New tests (E01–E08) for the 4-room catalog, capacity boundaries, and equipment filters."""

    def setUp(self):
        self.now = DEFAULT_NOW  # 480 (08:00)

    def test_e01_exact_capacity_accepted_vs_insufficient_capacity_rejected(self):
        """E01 (Capacity Boundary): Exact room capacity (24 for R-101) passes; 25 is rejected."""
        room_r101 = get_room_by_id("R-101")  # capacity = 24
        # Exact capacity match: min_capacity == 24 -> Available
        ev_exact = evaluate_room(room_r101, 600, 660, self.now, min_capacity=24)
        self.assertTrue(ev_exact.result.is_available)
        self.assertEqual(ev_exact.result.code, "AVAILABLE")

        # 1 over capacity: min_capacity == 25 -> Rejected with INSUFFICIENT_CAPACITY
        ev_over = evaluate_room(room_r101, 600, 660, self.now, min_capacity=25)
        self.assertFalse(ev_over.result.is_available)
        self.assertEqual(ev_over.result.code, "INSUFFICIENT_CAPACITY")

        # Catalog filter boundary: min_capacity=24 includes R-101 (24) & R-204 (80); min_capacity=25 leaves only R-204
        self.assertEqual([r.room_id for r in filter_rooms(ROOMS, min_capacity=24)], ["R-101", "R-204"])
        self.assertEqual([r.room_id for r in filter_rooms(ROOMS, min_capacity=25)], ["R-204"])

    def test_e02_maximum_catalog_capacity_boundary_80_vs_81(self):
        """E02 (Capacity Boundary): min_capacity=80 matches R-204 (cap 80); min_capacity=81 matches no rooms."""
        self.assertEqual([r.room_id for r in filter_rooms(ROOMS, min_capacity=80)], ["R-204"])
        self.assertEqual(filter_rooms(ROOMS, min_capacity=81), [])

    def test_e03_required_equipment_subset_and_case_insensitivity(self):
        """E03 (Equipment Filter): Rooms containing all requested equipment (case-insensitive) are returned."""
        # R-101 and R-204 both have projector + whiteboard + hdmi (R-302 is blocked)
        matched = filter_rooms(ROOMS, required_equipment=["PROJECTOR", "Whiteboard", "hdmi"])
        self.assertEqual([r.room_id for r in matched], ["R-101", "R-204"])

        # Requiring microphone + video_conferencing narrows to R-204 only
        lecture_rooms = filter_rooms(ROOMS, required_equipment=["microphone", "video_conferencing"])
        self.assertEqual([r.room_id for r in lecture_rooms], ["R-204"])

    def test_e04_missing_equipment_rejected_with_specific_feedback(self):
        """E04 (Equipment Boundary): Room missing even one requested item is rejected with MISSING_EQUIPMENT."""
        room_r101 = get_room_by_id("R-101")  # has projector, whiteboard, hdmi (no microphone)
        ev = evaluate_room(
            room_r101,
            start=600,
            end=660,
            now=self.now,
            min_capacity=20,
            required_equipment=["projector", "microphone"],
        )
        self.assertFalse(ev.result.is_available)
        self.assertEqual(ev.result.code, "MISSING_EQUIPMENT")
        self.assertIn("microphone", ev.result.message)

    def test_e05_blocked_room_never_reported_as_available(self):
        """E05 (AC3 + Filters): Blocked room R-302 is never returned even when capacity, equipment, and slot match."""
        room_r302 = get_room_by_id("R-302")  # blocked=True, cap=30, has robotics_kit & 3d_printer
        self.assertTrue(room_r302.blocked)

        # Direct evaluation on free slot [720, 780) must reject with ROOM_BLOCKED
        ev = evaluate_room(
            room_r302,
            start=720,
            end=780,
            now=self.now,
            min_capacity=10,
            required_equipment=["robotics_kit"],
        )
        self.assertFalse(ev.result.is_available)
        self.assertEqual(ev.result.code, "ROOM_BLOCKED")

        # Search across catalog for robotics_kit must return empty list
        available = find_available_rooms(
            start=720,
            end=780,
            now=self.now,
            min_capacity=10,
            required_equipment=["robotics_kit"],
        )
        self.assertEqual(available, [])

    def test_e06_combined_filters_with_overlap_and_duration_rules(self):
        """E06 (Combined Rules): find_available_rooms enforces capacity, equipment, overlap, and 120m cap together."""
        # At 600–660 (10:00–11:00):
        # - R-101 (cap 24, projector) is free between [540, 600) and [660, 720) -> AVAILABLE
        # - R-204 (cap 80, projector) has booking [600, 720) -> OVERLAP
        # - R-110 (cap 8, no projector) -> INSUFFICIENT_CAPACITY & MISSING_EQUIPMENT
        # - R-302 (cap 30, projector) -> ROOM_BLOCKED
        avail = find_available_rooms(
            start=600,
            end=660,
            now=self.now,
            min_capacity=24,
            required_equipment=["projector"],
        )
        self.assertEqual([r.room_id for r in avail], ["R-101"])

        # Same filter over a 121-minute window [960, 1081) -> rejected by 120m rule
        avail_over_120 = find_available_rooms(
            start=960,
            end=1081,
            now=self.now,
            min_capacity=24,
            required_equipment=["projector"],
        )
        self.assertEqual(avail_over_120, [])

    def test_e07_invalid_capacity_filter_values_rejected(self):
        """E07 (Input Validation): Zero, negative, or boolean min_capacity values are rejected."""
        room_r101 = get_room_by_id("R-101")
        for bad_cap in [0, -5, True, False]:
            self.assertEqual(filter_rooms(ROOMS, min_capacity=bad_cap), [])
            ev = evaluate_room(room_r101, 600, 660, self.now, min_capacity=bad_cap)
            self.assertFalse(ev.result.is_available)
            self.assertEqual(ev.result.code, "INVALID_CAPACITY")

    def test_e08_four_room_catalog_and_mobile_ui_rendering(self):
        """E08 (Catalog & AC5/AC6 UI): Verifies 4-room catalog integrity and narrow/mobile HTML output."""
        rooms = get_all_rooms()
        self.assertEqual([r.room_id for r in rooms], ["R-101", "R-204", "R-110", "R-302"])
        html_out = render_mobile_html(
            start=600,
            end=660,
            now=self.now,
            min_capacity=24,
            required_equipment=["projector"],
        )
        self.assertIn('name="viewport" content="width=device-width, initial-scale=1.0"', html_out)
        self.assertIn("max-width: 480px", html_out)
        self.assertIn("Available", html_out)
        self.assertIn("Unavailable", html_out)


class TestRiskMitigations(unittest.TestCase):
    """Targeted tests (M01–M04) verifying mitigations for confirmed risks R1 and R2."""

    def test_m01_invalid_and_out_of_bounds_now_rejected(self):
        """M01 (R1): Non-integer/bool and out-of-bounds `now` values fail cleanly without TypeError."""
        for bad_now in [True, False, "480", 480.5, None]:
            res = evaluate_booking(600, 660, bad_now, False, [])
            self.assertFalse(res.is_available)
            self.assertEqual(res.code, "INVALID_TYPE")
            self.assertFalse(can_book(600, 660, bad_now, False, []))

        for oob_now in [-1, -100, 1441, 2000]:
            res = evaluate_booking(600, 660, oob_now, False, [])
            self.assertFalse(res.is_available)
            self.assertEqual(res.code, "OUT_OF_BOUNDS")
            self.assertFalse(can_book(600, 660, oob_now, False, []))

        self.assertEqual(evaluate_booking(1, 60, 0, False, []).code, "AVAILABLE")
        self.assertEqual(evaluate_booking(1400, 1440, 1440, False, []).code, "NOT_AFTER_NOW")

    def test_m02_malformed_and_inverted_existing_bookings_rejected_without_mutation(self):
        """M02 (R1): Malformed or inverted `existing` intervals are rejected without mutating input."""
        malformed_inputs = [
            None,
            "600-660",
            {"a": 1},
            [None],
            [("600", 660)],
            [(True, 660)],
            [(600,)],
            [(600, 660, 700)],
            [(700, 600)],
            [(600, 600)],
            [(-1, 60)],
            [(1380, 1441)],
            [(500, 520), (700, 600)],
        ]
        for bad_existing in malformed_inputs:
            res = evaluate_booking(610, 650, 480, False, bad_existing)
            self.assertFalse(res.is_available)
            self.assertEqual(res.code, "INVALID_EXISTING_BOOKINGS")
            self.assertFalse(can_book(610, 650, 480, False, bad_existing))

        inverted = [(700, 600)]
        evaluate_booking(610, 650, 480, False, inverted)
        self.assertEqual(inverted, [(700, 600)])

    def test_m03_render_mobile_html_escapes_slot_and_now_inputs(self):
        """M03 (R2): Unvalidated string `start`/`end` inputs are HTML-escaped in rendered output."""
        html_out = render_mobile_html(
            start="<script>alert(1)</script>",
            end='"><img src=x>',
            now=480,
        )
        self.assertNotIn("<script>", html_out)
        self.assertNotIn("<img src=x>", html_out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)
        self.assertIn("&quot;&gt;&lt;img src=x&gt;", html_out)
        self.assertIn("INVALID_TYPE", html_out)

    def test_m04_render_mobile_html_handles_invalid_now_safely(self):
        """M04 (R2+R1): Invalid `now` values do not crash `render_mobile_html` or inject HTML."""
        for bad_now in ["<svg onload=1>", None, True, -5, 2000]:
            html_out = render_mobile_html(start=600, end=660, now=bad_now)
            self.assertNotIn("<svg", html_out)
            self.assertIn("(invalid)", html_out)


class TestPractice12ScenarioT1ToT8(unittest.TestCase):
    """Required acceptance tests T1–T8 for Room R-101 using start time + duration."""

    def setUp(self):
        self.room = get_room_by_id("R-101")
        self.now = DEFAULT_NOW  # 480 (08:00)
        # 09:00-10:00, 11:00-12:00, 14:00-15:30
        self.existing = [(540, 600), (660, 720), (840, 930)]

    def test_t1_valid_free_time_slot_available(self):
        """T1 (AC1-AC5): Valid free time slot (12:30, 60 min, open) -> Available."""
        res = evaluate_booking_by_duration("12:30", 60, self.now, False, self.existing)
        self.assertTrue(res.is_available)
        self.assertEqual(res.code, "AVAILABLE")
        self.assertIn("Available:", res.message)
        self.assertTrue(can_book_by_duration(750, 60, self.now, False, self.existing))

    def test_t2_overlaps_existing_booking_unavailable(self):
        """T2 (AC3): Overlaps an existing booking (09:30, 60 min overlaps 09:00-10:00) -> Unavailable."""
        res = evaluate_booking_by_duration("09:30", 60, self.now, False, self.existing)
        self.assertFalse(res.is_available)
        self.assertEqual(res.code, "OVERLAP")
        self.assertIn("09:00–10:00", res.message)

    def test_t3_blocked_room_unavailable(self):
        """T3 (AC4): Blocked room (12:30, 60 min, blocked=True) -> Unavailable."""
        res = evaluate_booking_by_duration("12:30", 60, self.now, True, self.existing)
        self.assertFalse(res.is_available)
        self.assertEqual(res.code, "ROOM_BLOCKED")
        ev = evaluate_room_by_duration(self.room, "12:30", 60, self.now, blocked_override=True)
        self.assertFalse(ev.result.is_available)
        self.assertEqual(ev.result.code, "ROOM_BLOCKED")

    def test_t4_duration_zero_validation_error(self):
        """T4 (AC2, AC6): Duration = 0 (and negative duration) -> clear validation error."""
        res_zero = evaluate_booking_by_duration("10:00", 0, self.now, False, self.existing)
        self.assertFalse(res_zero.is_available)
        self.assertEqual(res_zero.code, "INVALID_DURATION")
        self.assertIn("greater than 0", res_zero.message)

        res_neg = evaluate_booking_by_duration("10:00", -15, self.now, False, self.existing)
        self.assertFalse(res_neg.is_available)
        self.assertEqual(res_neg.code, "INVALID_DURATION")

    def test_t5_duration_121_minutes_validation_error(self):
        """T5 (AC2, AC6): Duration = 121 minutes -> validation error; 120 minutes -> Available."""
        res_121 = evaluate_booking_by_duration("15:30", 121, self.now, False, self.existing)
        self.assertFalse(res_121.is_available)
        self.assertEqual(res_121.code, "DURATION_EXCEEDED")

        res_120 = evaluate_booking_by_duration("15:30", 120, self.now, False, self.existing)
        self.assertTrue(res_120.is_available)
        self.assertEqual(res_120.code, "AVAILABLE")

    def test_t10_duration_121_validation_message_regression(self):
        """Issue #2 regression: 121-minute request returns clear range guidance without mutating data."""
        snapshot = list(self.existing)
        expected_msg = (
            "Invalid input: Requested duration (121 min) exceeds "
            "the 120-minute maximum. Please choose a duration "
            "between 1 and 120 minutes."
        )

        res_by_dur = evaluate_booking_by_duration("15:30", 121, self.now, False, self.existing)
        self.assertFalse(res_by_dur.is_available)
        self.assertEqual(res_by_dur.code, "DURATION_EXCEEDED")
        self.assertEqual(res_by_dur.message, expected_msg)

        res_direct = evaluate_booking(930, 1051, self.now, False, self.existing)
        self.assertFalse(res_direct.is_available)
        self.assertEqual(res_direct.code, "DURATION_EXCEEDED")
        self.assertEqual(res_direct.message, expected_msg)

        self.assertEqual(self.existing, snapshot)

    def test_t6_start_time_in_past_validation_error(self):
        """T6 (AC1, AC6): Start time in the past (07:30) or equal to now (08:00) -> validation error."""
        res_past = evaluate_booking_by_duration("07:30", 30, self.now, False, self.existing)
        self.assertFalse(res_past.is_available)
        self.assertEqual(res_past.code, "NOT_AFTER_NOW")

        res_equal = evaluate_booking_by_duration("08:00", 30, self.now, False, self.existing)
        self.assertFalse(res_equal.is_available)
        self.assertEqual(res_equal.code, "NOT_AFTER_NOW")

    def test_t7_back_to_back_touching_slot_available(self):
        """T7 (AC3, AC5): Back-to-back slot 10:00 (60 min) touching 09:00-10:00 & 11:00-12:00 -> Available."""
        res = evaluate_booking_by_duration("10:00", 60, self.now, False, self.existing)
        self.assertTrue(res.is_available)
        self.assertEqual(res.code, "AVAILABLE")
        ev = evaluate_room_by_duration(self.room, "10:00", 60, self.now)
        self.assertTrue(ev.result.is_available)
        self.assertEqual(ev.result.code, "AVAILABLE")

    def test_t8_existing_booking_data_unchanged_after_checks(self):
        """T8 (AC5): Existing booking data and R-101 catalog remain completely unchanged after checks."""
        snapshot = list(self.existing)
        evaluate_booking_by_duration("12:30", 60, self.now, False, self.existing)
        evaluate_booking_by_duration("09:30", 60, self.now, False, self.existing)
        evaluate_booking_by_duration("12:30", 60, self.now, True, self.existing)
        evaluate_booking_by_duration("10:00", 0, self.now, False, self.existing)
        evaluate_booking_by_duration("15:30", 121, self.now, False, self.existing)
        evaluate_booking_by_duration("07:30", 30, self.now, False, self.existing)
        can_book_by_duration("10:00", 60, self.now, False, self.existing)
        evaluate_room_by_duration(self.room, "10:00", 60, self.now, blocked_override=True)

        self.assertEqual(self.existing, snapshot)
        self.assertEqual(ROOMS[0].existing, ((540, 600), (660, 720), (840, 930)))
        self.assertFalse(ROOMS[0].blocked)

    def test_t9_invalid_hhmm_and_type_inputs_rejected(self):
        """T9 (AC6): Malformed HH:MM strings, booleans, and non-bool blocked status return clear errors."""
        self.assertIsNone(parse_hhmm("25:00"))
        self.assertIsNone(parse_hhmm("10:60"))
        self.assertEqual(
            evaluate_booking_by_duration("25:00", 60, self.now, False, self.existing).code,
            "INVALID_TIME_FORMAT",
        )
        self.assertEqual(
            evaluate_booking_by_duration("<script>alert(1)</script>", 60, self.now, False, self.existing).code,
            "INVALID_TIME_FORMAT",
        )
        self.assertEqual(
            evaluate_booking_by_duration("10:00", True, self.now, False, self.existing).code,
            "INVALID_TYPE",
        )
        self.assertEqual(
            evaluate_booking_by_duration("10:00", 60, self.now, "true", self.existing).code,
            "INVALID_TYPE",
        )


if __name__ == "__main__":
    unittest.main()
