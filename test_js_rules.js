/**
 * Automated parity tests (T1-T8 + input validation/XSS) for `booking_rules.js`.
 * Run with: node test_js_rules.js
 */
"use strict";

const assert = require("node:assert/strict");
const rules = require("./booking_rules.js");

const NOW = rules.DEFAULT_NOW; // 480 (08:00)
const R101_EXISTING = rules.ROOM_R101.existing; // [[540, 600], [660, 720], [840, 930]]

const results = [];

function runTest(id, description, fn) {
  fn();
  results.push({ id, description, status: "PASS" });
}

// T1: valid free time slot -> Available
runTest("T1", "Valid free time slot (12:30, 60 min, open) -> Available", () => {
  const res = rules.evaluateBookingByDuration("12:30", 60, NOW, false, R101_EXISTING);
  assert.equal(res.isAvailable, true);
  assert.equal(res.code, "AVAILABLE");
  assert.match(res.message, /Available:/);
});

// T2: overlaps with an existing booking -> Unavailable
runTest("T2", "Overlaps existing booking (09:30, 60 min, open) -> Unavailable", () => {
  const res = rules.evaluateBookingByDuration("09:30", 60, NOW, false, R101_EXISTING);
  assert.equal(res.isAvailable, false);
  assert.equal(res.code, "OVERLAP");
  assert.match(res.message, /09:00\u201310:00/);
});

// T3: blocked room -> Unavailable
runTest("T3", "Blocked room (12:30, 60 min, blocked=true) -> Unavailable", () => {
  const res = rules.evaluateBookingByDuration("12:30", 60, NOW, true, R101_EXISTING);
  assert.equal(res.isAvailable, false);
  assert.equal(res.code, "ROOM_BLOCKED");
});

// T4: duration = 0 -> validation error
runTest("T4", "Duration = 0 (10:00, 0 min) -> validation error", () => {
  const res = rules.evaluateBookingByDuration("10:00", 0, NOW, false, R101_EXISTING);
  assert.equal(res.isAvailable, false);
  assert.equal(res.code, "INVALID_DURATION");
  assert.match(res.message, /greater than 0/);
});

// T5: duration = 121 minutes -> validation error
runTest("T5", "Duration = 121 minutes (15:30, 121 min) -> validation error", () => {
  const res121 = rules.evaluateBookingByDuration("15:30", 121, NOW, false, R101_EXISTING);
  assert.equal(res121.isAvailable, false);
  assert.equal(res121.code, "DURATION_EXCEEDED");

  const res120 = rules.evaluateBookingByDuration("15:30", 120, NOW, false, R101_EXISTING);
  assert.equal(res120.isAvailable, true);
  assert.equal(res120.code, "AVAILABLE");
});

// REG121 (Issue #2): regression test for improved 121-minute validation message and immutability
runTest("REG121", "Issue #2 regression: 121-minute feedback gives valid range and keeps bookings unchanged", () => {
  const mutableCopy = [
    [540, 600],
    [660, 720],
    [840, 930],
  ];
  const snapshot = JSON.stringify(mutableCopy);
  const expectedMessage =
    "Invalid input: Requested duration (121 min) exceeds the 120-minute maximum. Please choose a duration between 1 and 120 minutes.";

  const resByDur = rules.evaluateBookingByDuration("15:30", 121, NOW, false, mutableCopy);
  assert.equal(resByDur.isAvailable, false);
  assert.equal(resByDur.code, "DURATION_EXCEEDED");
  assert.equal(resByDur.message, expectedMessage);

  const resDirect = rules.evaluateBooking(930, 1051, NOW, false, mutableCopy);
  assert.equal(resDirect.isAvailable, false);
  assert.equal(resDirect.code, "DURATION_EXCEEDED");
  assert.equal(resDirect.message, expectedMessage);

  assert.equal(JSON.stringify(mutableCopy), snapshot);
});

// T6: start time in the past -> validation error
runTest("T6", "Start time in the past (07:30, 30 min, now=08:00) -> validation error", () => {
  const resPast = rules.evaluateBookingByDuration("07:30", 30, NOW, false, R101_EXISTING);
  assert.equal(resPast.isAvailable, false);
  assert.equal(resPast.code, "NOT_AFTER_NOW");

  const resEqual = rules.evaluateBookingByDuration("08:00", 30, NOW, false, R101_EXISTING);
  assert.equal(resEqual.isAvailable, false);
  assert.equal(resEqual.code, "NOT_AFTER_NOW");
});

// T7: back-to-back time slot (touching existing booking without overlap) -> Available
runTest("T7", "Back-to-back slot (10:00, 60 min) touching 09:00-10:00 & 11:00-12:00 -> Available", () => {
  const res = rules.evaluateBookingByDuration("10:00", 60, NOW, false, R101_EXISTING);
  assert.equal(res.isAvailable, true);
  assert.equal(res.code, "AVAILABLE");
});

// T8: existing booking data stays unchanged after checks
runTest("T8", "Existing booking data stays unchanged after running all checks", () => {
  const mutableCopy = [
    [540, 600],
    [660, 720],
    [840, 930],
  ];
  const snapshot = JSON.stringify(mutableCopy);

  rules.evaluateBookingByDuration("12:30", 60, NOW, false, mutableCopy);
  rules.evaluateBookingByDuration("09:30", 60, NOW, false, mutableCopy);
  rules.evaluateBookingByDuration("12:30", 60, NOW, true, mutableCopy);
  rules.evaluateBookingByDuration("10:00", 0, NOW, false, mutableCopy);
  rules.evaluateBookingByDuration("15:30", 121, NOW, false, mutableCopy);
  rules.evaluateBookingByDuration("07:30", 30, NOW, false, mutableCopy);
  rules.evaluateBookingByDuration("10:00", 60, NOW, false, mutableCopy);

  assert.equal(JSON.stringify(mutableCopy), snapshot);
  assert.deepEqual(rules.ROOM_R101.existing, [
    [540, 600],
    [660, 720],
    [840, 930],
  ]);
});

// Extra security/type boundary check
runTest("SEC", "Rejects malformed/XSS strings, booleans, floats, and NaN", () => {
  assert.equal(
    rules.evaluateBookingByDuration("<script>alert(1)</script>", 60, NOW, false, R101_EXISTING).code,
    "INVALID_TIME_FORMAT"
  );
  assert.equal(
    rules.evaluateBookingByDuration("10:00", "30.5", NOW, false, R101_EXISTING).code,
    "INVALID_TYPE"
  );
  assert.equal(
    rules.evaluateBookingByDuration("10:00", Number.NaN, NOW, false, R101_EXISTING).code,
    "INVALID_TYPE"
  );
  assert.equal(
    rules.evaluateBookingByDuration("10:00", true, NOW, false, R101_EXISTING).code,
    "INVALID_TYPE"
  );
  assert.equal(
    rules.evaluateBookingByDuration(true, 60, NOW, false, R101_EXISTING).code,
    "INVALID_TYPE"
  );
  assert.equal(
    rules.evaluateBookingByDuration("10:00", 60, NOW, "true", R101_EXISTING).code,
    "INVALID_TYPE"
  );
});

for (const item of results) {
  console.log(`${item.id} (${item.status}): ${item.description}`);
}
console.log(`Ran ${results.length} JS tests: ALL PASSED`);
