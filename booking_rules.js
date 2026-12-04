/**
 * Smart Campus Room Availability Checker — Pure JavaScript Rules Module.
 *
 * Mirrors `booking.py` acceptance criteria (AC1-AC6) with zero DOM access and
 * zero mutation of caller-supplied `existing` booking intervals.
 * Usable both in the browser (`globalThis.BookingRules`) and Node.js (`module.exports`).
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.BookingRules = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const DAY_START = 0;
  const DAY_END = 1440;
  const MAX_DURATION = 120;
  const DEFAULT_NOW = 480; // 08:00

  function deepFreeze(obj) {
    if (obj && typeof obj === "object" && !Object.isFrozen(obj)) {
      Object.freeze(obj);
      Object.keys(obj).forEach(function (key) {
        deepFreeze(obj[key]);
      });
    }
    return obj;
  }

  const ROOM_R101 = deepFreeze({
    roomId: "R-101",
    name: "Ada Lovelace Seminar Room",
    building: "Main Academic Block",
    capacity: 24,
    equipment: ["projector", "whiteboard", "hdmi"],
    blocked: false,
    existing: [
      [540, 600], // 09:00-10:00
      [660, 720], // 11:00-12:00
      [840, 930], // 14:00-15:30
    ],
  });

  const PRESET_SCENARIOS = deepFreeze([
    {
      id: "T1",
      label: "T1 · Valid free slot (12:30, 60m)",
      start: "12:30",
      duration: 60,
      blocked: false,
      expectedAvailable: true,
      expectedCode: "AVAILABLE",
    },
    {
      id: "T2",
      label: "T2 · Overlap (09:30, 60m)",
      start: "09:30",
      duration: 60,
      blocked: false,
      expectedAvailable: false,
      expectedCode: "OVERLAP",
    },
    {
      id: "T3",
      label: "T3 · Blocked room (12:30, 60m, blocked)",
      start: "12:30",
      duration: 60,
      blocked: true,
      expectedAvailable: false,
      expectedCode: "ROOM_BLOCKED",
    },
    {
      id: "T4",
      label: "T4 · Duration = 0 (10:00, 0m)",
      start: "10:00",
      duration: 0,
      blocked: false,
      expectedAvailable: false,
      expectedCode: "INVALID_DURATION",
    },
    {
      id: "T5",
      label: "T5 · Duration = 121 (15:30, 121m)",
      start: "15:30",
      duration: 121,
      blocked: false,
      expectedAvailable: false,
      expectedCode: "DURATION_EXCEEDED",
    },
    {
      id: "T6",
      label: "T6 · Start in past (07:30, 30m)",
      start: "07:30",
      duration: 30,
      blocked: false,
      expectedAvailable: false,
      expectedCode: "NOT_AFTER_NOW",
    },
    {
      id: "T7",
      label: "T7 · Back-to-back (10:00, 60m)",
      start: "10:00",
      duration: 60,
      blocked: false,
      expectedAvailable: true,
      expectedCode: "AVAILABLE",
    },
    {
      id: "T8",
      label: "T8 · Existing bookings unchanged",
      start: "12:30",
      duration: 60,
      blocked: false,
      expectedAvailable: true,
      expectedCode: "AVAILABLE",
    },
  ]);

  function isStrictInt(value) {
    return typeof value === "number" && Number.isInteger(value);
  }

  function formatMinutes(minutes) {
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return String(hours).padStart(2, "0") + ":" + String(mins).padStart(2, "0");
  }

  function parseHHMM(value) {
    if (typeof value !== "string") {
      return null;
    }
    const text = value.trim();
    const parts = text.split(":");
    if (parts.length !== 2) {
      return null;
    }
    const hStr = parts[0];
    const mStr = parts[1];
    if (!/^\d{1,2}$/.test(hStr) || !/^\d{2}$/.test(mStr)) {
      return null;
    }
    const hours = Number(hStr);
    const mins = Number(mStr);
    if (hours === 24 && mins === 0) {
      return DAY_END;
    }
    if (hours >= 0 && hours <= 23 && mins >= 0 && mins <= 59) {
      return hours * 60 + mins;
    }
    return null;
  }

  function parseDurationInput(value) {
    if (isStrictInt(value)) {
      return value;
    }
    if (typeof value === "string") {
      const trimmed = value.trim();
      if (/^-?\d+$/.test(trimmed)) {
        const parsed = Number(trimmed);
        return Number.isSafeInteger(parsed) ? parsed : null;
      }
    }
    return null;
  }

  function validateExistingBookings(existing) {
    if (!Array.isArray(existing)) {
      return null;
    }
    const validated = [];
    for (let i = 0; i < existing.length; i += 1) {
      const interval = existing[i];
      if (!Array.isArray(interval) || interval.length !== 2) {
        return null;
      }
      const bookedStart = interval[0];
      const bookedEnd = interval[1];
      if (!isStrictInt(bookedStart) || !isStrictInt(bookedEnd)) {
        return null;
      }
      if (bookedStart < DAY_START || bookedEnd > DAY_END || bookedStart >= bookedEnd) {
        return null;
      }
      validated.push([bookedStart, bookedEnd]);
    }
    return validated;
  }

  function makeResult(isAvailable, code, message, startMinutes, endMinutes, durationMinutes) {
    return {
      isAvailable: isAvailable,
      code: code,
      message: message,
      startMinutes: startMinutes !== undefined ? startMinutes : null,
      endMinutes: endMinutes !== undefined ? endMinutes : null,
      durationMinutes: durationMinutes !== undefined ? durationMinutes : null,
    };
  }

  function evaluateBooking(start, end, now, blocked, existing) {
    if (!isStrictInt(start) || !isStrictInt(end)) {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Unavailable: Start and end times must be integer minutes."
      );
    }

    if (!isStrictInt(now)) {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Unavailable: Current time (now) must be an integer minute value."
      );
    }

    if (typeof blocked !== "boolean") {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Invalid input: Room blocked status must be true or false."
      );
    }

    if (start < DAY_START || end > DAY_END || now < DAY_START || now > DAY_END) {
      return makeResult(
        false,
        "OUT_OF_BOUNDS",
        "Unavailable: Times must fall within the day (" +
          DAY_START +
          ".." +
          DAY_END +
          " minutes / 00:00\u201324:00)."
      );
    }

    if (start >= end) {
      return makeResult(
        false,
        "INVALID_ORDER",
        "Unavailable: Start time must be strictly earlier than end time."
      );
    }

    const duration = end - start;

    if (start <= now) {
      return makeResult(
        false,
        "NOT_AFTER_NOW",
        "Unavailable: Start time (" +
          formatMinutes(start) +
          ") must be strictly after the current time (" +
          formatMinutes(now) +
          ").",
        start,
        end,
        duration
      );
    }

    if (duration > MAX_DURATION) {
      return makeResult(
        false,
        "DURATION_EXCEEDED",
        "Invalid input: Requested duration (" +
          duration +
          " min) exceeds the " +
          MAX_DURATION +
          "-minute maximum. Please choose a duration between 1 and " +
          MAX_DURATION +
          " minutes.",
        start,
        end,
        duration
      );
    }

    if (blocked) {
      return makeResult(
        false,
        "ROOM_BLOCKED",
        "Unavailable: The selected room is currently blocked.",
        start,
        end,
        duration
      );
    }

    const validatedExisting = validateExistingBookings(existing);
    if (validatedExisting === null) {
      return makeResult(
        false,
        "INVALID_EXISTING_BOOKINGS",
        "Unavailable: Existing bookings must be valid (start, end) integer intervals within " +
          DAY_START +
          ".." +
          DAY_END +
          ".",
        start,
        end,
        duration
      );
    }

    for (let i = 0; i < validatedExisting.length; i += 1) {
      const bookedStart = validatedExisting[i][0];
      const bookedEnd = validatedExisting[i][1];
      if (start < bookedEnd && bookedStart < end) {
        return makeResult(
          false,
          "OVERLAP",
          "Unavailable: Requested slot (" +
            formatMinutes(start) +
            "\u2013" +
            formatMinutes(end) +
            ") overlaps with existing booking (" +
            formatMinutes(bookedStart) +
            "\u2013" +
            formatMinutes(bookedEnd) +
            ").",
          start,
          end,
          duration
        );
      }
    }

    return makeResult(
      true,
      "AVAILABLE",
      "Available: Slot " +
        formatMinutes(start) +
        "\u2013" +
        formatMinutes(end) +
        " (" +
        duration +
        " min) is open for booking.",
      start,
      end,
      duration
    );
  }

  function evaluateBookingByDuration(start, duration, now, blocked, existing) {
    const resolvedNow = now === undefined ? DEFAULT_NOW : now;
    const resolvedBlocked = blocked === undefined ? false : blocked;
    const resolvedExisting = existing === undefined ? ROOM_R101.existing : existing;

    if (typeof resolvedBlocked !== "boolean") {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Invalid input: Room blocked status must be true or false."
      );
    }

    let nowMins = null;
    if (typeof resolvedNow === "string") {
      nowMins = parseHHMM(resolvedNow);
      if (nowMins === null) {
        return makeResult(
          false,
          "INVALID_TIME_FORMAT",
          "Invalid input: Current time (now) must be in HH:MM format (00:00\u201324:00)."
        );
      }
    } else if (isStrictInt(resolvedNow)) {
      nowMins = resolvedNow;
    } else {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Unavailable: Current time (now) must be an integer minute value."
      );
    }

    if (nowMins < DAY_START || nowMins > DAY_END) {
      return makeResult(
        false,
        "OUT_OF_BOUNDS",
        "Unavailable: Current time must fall within " +
          DAY_START +
          ".." +
          DAY_END +
          " minutes (00:00\u201324:00)."
      );
    }

    let startMins = null;
    if (typeof start === "string") {
      startMins = parseHHMM(start);
      if (startMins === null) {
        return makeResult(
          false,
          "INVALID_TIME_FORMAT",
          "Invalid input: Start time must be in HH:MM format (00:00\u201323:59)."
        );
      }
    } else if (isStrictInt(start)) {
      startMins = start;
    } else {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Invalid input: Start time must be an integer minute value or HH:MM time string."
      );
    }

    if (startMins < DAY_START || startMins >= DAY_END) {
      return makeResult(
        false,
        "OUT_OF_BOUNDS",
        "Invalid input: Start time must fall within the day (00:00\u201323:59).",
        startMins
      );
    }

    const durationMins = parseDurationInput(duration);
    if (durationMins === null) {
      return makeResult(
        false,
        "INVALID_TYPE",
        "Invalid input: Duration must be a whole number of minutes (1\u2013" +
          MAX_DURATION +
          ").",
        startMins
      );
    }

    if (durationMins <= 0) {
      return makeResult(
        false,
        "INVALID_DURATION",
        "Invalid input: Duration (" +
          durationMins +
          " min) must be greater than 0 minutes (1\u2013" +
          MAX_DURATION +
          " min).",
        startMins,
        null,
        durationMins
      );
    }

    if (durationMins > MAX_DURATION) {
      return makeResult(
        false,
        "DURATION_EXCEEDED",
        "Invalid input: Requested duration (" +
          durationMins +
          " min) exceeds the " +
          MAX_DURATION +
          "-minute maximum. Please choose a duration between 1 and " +
          MAX_DURATION +
          " minutes.",
        startMins,
        null,
        durationMins
      );
    }

    const endMins = startMins + durationMins;
    if (endMins > DAY_END) {
      return makeResult(
        false,
        "OUT_OF_BOUNDS",
        "Invalid input: Requested slot (" +
          formatMinutes(startMins) +
          " + " +
          durationMins +
          " min) extends past 24:00.",
        startMins,
        null,
        durationMins
      );
    }

    return evaluateBooking(startMins, endMins, nowMins, resolvedBlocked, resolvedExisting);
  }

  return deepFreeze({
    DAY_START: DAY_START,
    DAY_END: DAY_END,
    MAX_DURATION: MAX_DURATION,
    DEFAULT_NOW: DEFAULT_NOW,
    ROOM_R101: ROOM_R101,
    PRESET_SCENARIOS: PRESET_SCENARIOS,
    isStrictInt: isStrictInt,
    formatMinutes: formatMinutes,
    parseHHMM: parseHHMM,
    parseDurationInput: parseDurationInput,
    validateExistingBookings: validateExistingBookings,
    evaluateBooking: evaluateBooking,
    evaluateBookingByDuration: evaluateBookingByDuration,
  });
});
