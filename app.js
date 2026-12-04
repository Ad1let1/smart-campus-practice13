/**
 * Smart Campus Room Availability Checker — Browser UI Controller.
 *
 * Uses safe DOM textContent/createElement APIs only (never innerHTML) and
 * delegates all validation & availability rules to `BookingRules`.
 */
(function () {
  "use strict";

  const rules = globalThis.BookingRules;
  if (!rules) {
    return;
  }

  const form = document.getElementById("checker-form");
  const startInput = document.getElementById("start-time");
  const durationInput = document.getElementById("duration-minutes");
  const blockedInput = document.getElementById("room-blocked");
  const blockedPill = document.getElementById("blocked-state-pill");
  const resetBtn = document.getElementById("reset-btn");
  const presetContainer = document.getElementById("preset-buttons");
  const durationChipButtons = document.querySelectorAll("[data-duration-chip]");

  const verdictCard = document.getElementById("verdict-card");
  const verdictBadge = document.getElementById("verdict-badge");
  const outputBoolean = document.getElementById("output-boolean");
  const outputCode = document.getElementById("output-code");
  const outputMessage = document.getElementById("output-message");
  const outputWindow = document.getElementById("output-window");
  const scheduleList = document.getElementById("r101-schedule-list");
  const immutabilityNote = document.getElementById("immutability-note");

  if (!form || !startInput || !durationInput || !blockedInput) {
    return;
  }

  let activePresetId = null;

  function renderBlockedPill() {
    if (!blockedPill) {
      return;
    }
    const isBlocked = Boolean(blockedInput.checked);
    blockedPill.textContent = isBlocked ? "true (Blocked)" : "false (Open)";
    blockedPill.className = isBlocked ? "state-pill state-blocked" : "state-pill state-open";
  }

  function renderExistingBookings() {
    if (!scheduleList) {
      return;
    }
    while (scheduleList.firstChild) {
      scheduleList.removeChild(scheduleList.firstChild);
    }

    const existing = rules.ROOM_R101.existing;
    for (let i = 0; i < existing.length; i += 1) {
      const slot = existing[i];
      const li = document.createElement("li");
      li.className = "slot-chip";
      li.textContent = rules.formatMinutes(slot[0]) + "\u2013" + rules.formatMinutes(slot[1]);
      scheduleList.appendChild(li);
    }

    if (immutabilityNote) {
      const summary = existing
        .map(function (pair) {
          return rules.formatMinutes(pair[0]) + "\u2013" + rules.formatMinutes(pair[1]);
        })
        .join(", ");
      immutabilityNote.textContent =
        "Existing bookings unchanged (" + existing.length + " intervals): " + summary;
    }
  }

  function syncPresetHighlight(presetId) {
    activePresetId = presetId;
    if (!presetContainer) {
      return;
    }
    const buttons = presetContainer.querySelectorAll("button[data-preset-id]");
    buttons.forEach(function (btn) {
      btn.classList.toggle("is-active", btn.dataset.presetId === presetId);
    });
  }

  function runCheck() {
    const startVal = startInput.value;
    const durationVal = durationInput.value;
    const blockedVal = Boolean(blockedInput.checked);

    const result = rules.evaluateBookingByDuration(
      startVal,
      durationVal,
      rules.DEFAULT_NOW,
      blockedVal,
      rules.ROOM_R101.existing
    );

    if (verdictBadge) {
      verdictBadge.textContent = result.isAvailable ? "Available" : "Unavailable";
      verdictBadge.className = result.isAvailable
        ? "badge badge-available"
        : "badge badge-unavailable";
    }

    if (verdictCard) {
      verdictCard.classList.toggle("is-available", result.isAvailable);
      verdictCard.classList.toggle("is-unavailable", !result.isAvailable);
    }

    if (outputBoolean) {
      outputBoolean.textContent = result.isAvailable ? "true" : "false";
    }
    if (outputCode) {
      outputCode.textContent = result.code;
    }
    if (outputMessage) {
      outputMessage.textContent = result.message;
    }
    if (outputWindow) {
      if (result.startMinutes !== null && result.endMinutes !== null) {
        outputWindow.textContent =
          rules.formatMinutes(result.startMinutes) +
          "\u2013" +
          rules.formatMinutes(result.endMinutes) +
          " (" +
          result.durationMinutes +
          " min) vs now " +
          rules.formatMinutes(rules.DEFAULT_NOW);
      } else {
        outputWindow.textContent =
          "Input: start=" +
          (startVal || "(empty)") +
          ", duration=" +
          (durationVal === "" ? "(empty)" : durationVal + " min") +
          " vs now " +
          rules.formatMinutes(rules.DEFAULT_NOW);
      }
    }

    renderBlockedPill();
    renderExistingBookings();
  }

  function renderPresetButtons() {
    if (!presetContainer) {
      return;
    }
    while (presetContainer.firstChild) {
      presetContainer.removeChild(presetContainer.firstChild);
    }
    rules.PRESET_SCENARIOS.forEach(function (preset) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-btn";
      btn.dataset.presetId = preset.id;
      btn.textContent = preset.label;
      btn.addEventListener("click", function () {
        startInput.value = preset.start;
        durationInput.value = String(preset.duration);
        blockedInput.checked = Boolean(preset.blocked);
        syncPresetHighlight(preset.id);
        runCheck();
      });
      presetContainer.appendChild(btn);
    });
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    syncPresetHighlight(null);
    runCheck();
  });

  startInput.addEventListener("input", function () {
    syncPresetHighlight(null);
    runCheck();
  });

  durationInput.addEventListener("input", function () {
    syncPresetHighlight(null);
    runCheck();
  });

  blockedInput.addEventListener("change", function () {
    syncPresetHighlight(null);
    runCheck();
  });

  durationChipButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      durationInput.value = btn.dataset.durationChip || "60";
      syncPresetHighlight(null);
      runCheck();
    });
  });

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      startInput.value = "10:00";
      durationInput.value = "60";
      blockedInput.checked = false;
      syncPresetHighlight("T7");
      runCheck();
    });
  }

  renderPresetButtons();
  syncPresetHighlight(null);
  runCheck();
})();
