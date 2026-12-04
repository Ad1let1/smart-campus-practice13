"""
Smart Campus Room Availability Checker — UI Presentation Layer.

Responsible solely for formatting `RoomEvaluation` / `BookingResult` objects
into human-readable badges, equipment tags, schedule summaries, and a responsive
narrow/mobile HTML view (AC5, AC6). Contains zero validation or domain-rule logic.
"""

import argparse
import html
from pathlib import Path
from typing import Iterable

from booking import DAY_END, DAY_START, BookingResult, _is_strict_int, format_minutes
from filtering import (
    RoomEvaluation,
    evaluate_room,
    evaluate_room_by_duration,
    filter_rooms_by_availability,
)
from rooms_data import DEFAULT_NOW, ROOMS, get_room_by_id


def format_verdict_badge(result: BookingResult) -> str:
    """Return an unambiguous 'Available' or 'Unavailable' label (AC5)."""
    return "Available" if result.is_available else "Unavailable"


def format_existing_schedule(existing: tuple[tuple[int, int], ...] | list[tuple[int, int]]) -> str:
    """Format existing booking intervals as 'HH:MM–HH:MM' without mutating input (AC5)."""
    if not existing:
        return "None"
    return ", ".join(f"{format_minutes(s)}–{format_minutes(e)}" for s, e in existing)


def format_equipment_list(equipment: tuple[str, ...] | list[str]) -> str:
    """Format a room's equipment tuple into a comma-separated string."""
    if not equipment:
        return "None"
    return ", ".join(equipment)


def format_room_card_text(evaluation: RoomEvaluation) -> str:
    """Render a compact, narrow-screen-friendly text card for a room check (AC5, AC6)."""
    room = evaluation.room
    res = evaluation.result
    badge = format_verdict_badge(res)
    status_tag = "[BLOCKED]" if room.blocked else "[OPEN]"
    schedule_str = format_existing_schedule(room.existing)
    equip_str = format_equipment_list(room.equipment)
    return (
        f"{room.room_id} — {room.name} (cap. {room.capacity}) {status_tag}\n"
        f"  Status   : {badge}\n"
        f"  Feedback : {res.message}\n"
        f"  Equipment: {equip_str}\n"
        f"  Booked   : {schedule_str}"
    )


def render_mobile_html(
    start: int = 600,
    end: int = 660,
    now: int = DEFAULT_NOW,
    selected_room_id: str | None = None,
    building: str | None = None,
    min_capacity: int | None = None,
    required_equipment: Iterable[str] | None = None,
    only_available: bool = False,
) -> str:
    """Render a responsive, narrow/mobile-first HTML page for room availability (AC5, AC6)."""
    if selected_room_id:
        room = get_room_by_id(selected_room_id)
        evaluations = (
            [
                evaluate_room(
                    room,
                    start,
                    end,
                    now,
                    min_capacity=min_capacity,
                    required_equipment=required_equipment,
                )
            ]
            if room
            else []
        )
    else:
        evaluations = filter_rooms_by_availability(
            start=start,
            end=end,
            now=now,
            rooms=ROOMS,
            only_available=only_available,
            min_capacity=min_capacity,
            required_equipment=required_equipment,
            building=building,
        )

    cards_html: list[str] = []
    for ev in evaluations:
        badge = html.escape(format_verdict_badge(ev.result))
        badge_class = "badge-available" if ev.result.is_available else "badge-unavailable"
        schedule_text = html.escape(format_existing_schedule(ev.room.existing))
        equipment_text = html.escape(format_equipment_list(ev.room.equipment))
        cards_html.append(
            f"""
            <article class="room-card" data-room-id="{html.escape(ev.room.room_id)}">
              <div class="room-header">
                <div>
                  <h2 class="room-title">{html.escape(ev.room.room_id)} · {html.escape(ev.room.name)}</h2>
                  <p class="room-meta">{html.escape(ev.room.building)} · Capacity: {html.escape(str(ev.room.capacity))}</p>
                </div>
                <span class="badge {badge_class}" role="status">{badge}</span>
              </div>
              <p class="feedback" data-code="{html.escape(ev.result.code)}">{html.escape(ev.result.message)}</p>
              <p class="equipment"><strong>Equipment:</strong> {equipment_text}</p>
              <p class="schedule"><strong>Existing bookings:</strong> {schedule_text}</p>
            </article>
            """.strip()
        )

    cards_joined = "\n".join(cards_html) if cards_html else '<p class="empty">No matching rooms found.</p>'
    now_text = html.escape(str(now))
    now_hhmm = (
        format_minutes(now)
        if _is_strict_int(now) and DAY_START <= now <= DAY_END
        else "invalid"
    )
    start_text = html.escape(str(start))
    end_text = html.escape(str(end))

    r101 = get_room_by_id("R-101")
    r101_schedule = html.escape(format_existing_schedule(r101.existing)) if r101 else "None"
    r101_meta = (
        f"{html.escape(r101.room_id)} · {html.escape(r101.name)} · "
        f"{html.escape(r101.building)} · Capacity {html.escape(str(r101.capacity))}"
        if r101
        else "R-101"
    )
    r101_equip = html.escape(format_equipment_list(r101.equipment)) if r101 else "None"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; base-uri 'self';" />
  <title>Smart Campus Room Availability Checker</title>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --surface-alt: #f8fafc;
      --border: #cbd5e1;
      --border-soft: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --accent: #1d4ed8;
      --accent-hover: #1e40af;
      --accent-soft: #dbeafe;
      --ok-bg: #dcfce7;
      --ok-text: #166534;
      --ok-border: #86efac;
      --err-bg: #fee2e2;
      --err-text: #991b1b;
      --err-border: #fca5a5;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 1rem;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .container {{
      max-width: 480px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }}
    header.page-header,
    .panel,
    .room-card {{
      background: var(--surface);
      border: 1px solid var(--border-soft);
      border-radius: 14px;
      padding: 1rem 1.125rem;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .eyebrow {{
      margin: 0 0 0.25rem 0;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--accent);
    }}
    h1 {{ margin: 0 0 0.35rem 0; font-size: 1.35rem; line-height: 1.25; }}
    h2 {{ margin: 0 0 0.5rem 0; font-size: 1.05rem; }}
    .summary {{ margin: 0; font-size: 0.875rem; color: var(--muted); }}
    .workspace-grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 1rem;
      align-items: start;
    }}
    .field {{
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      margin-bottom: 0.9rem;
    }}
    .field label {{
      font-size: 0.875rem;
      font-weight: 600;
    }}
    .field-hint {{
      margin: 0;
      font-size: 0.75rem;
      color: var(--muted);
    }}
    input[type="time"],
    input[type="number"] {{
      width: 100%;
      padding: 0.6rem 0.75rem;
      border: 1px solid var(--border);
      border-radius: 10px;
      font-size: 1rem;
      font-family: inherit;
      color: var(--text);
      background: var(--surface);
    }}
    input:focus {{
      outline: 2px solid var(--accent);
      outline-offset: 1px;
    }}
    .chip-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-top: 0.35rem;
    }}
    .chip-btn,
    .preset-btn {{
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text);
      border-radius: 999px;
      padding: 0.35rem 0.7rem;
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .chip-btn:hover,
    .preset-btn:hover {{
      border-color: var(--accent);
      background: var(--accent-soft);
    }}
    .preset-btn.is-active {{
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
    }}
    .toggle-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      padding: 0.65rem 0.75rem;
      border: 1px solid var(--border-soft);
      border-radius: 10px;
      background: var(--surface-alt);
      margin-bottom: 1rem;
    }}
    .toggle-label {{
      display: flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.875rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .toggle-label input {{
      width: 1.1rem;
      height: 1.1rem;
      accent-color: var(--accent);
    }}
    .state-pill {{
      font-size: 0.75rem;
      font-weight: 700;
      padding: 0.2rem 0.55rem;
      border-radius: 999px;
    }}
    .state-open {{ background: var(--ok-bg); color: var(--ok-text); }}
    .state-blocked {{ background: var(--err-bg); color: var(--err-text); }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }}
    .btn-primary,
    .btn-secondary {{
      border-radius: 10px;
      padding: 0.65rem 1rem;
      font-size: 0.9rem;
      font-weight: 700;
      cursor: pointer;
      border: 1px solid transparent;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #ffffff;
      flex: 1 1 160px;
    }}
    .btn-primary:hover {{ background: var(--accent-hover); }}
    .btn-secondary {{
      background: var(--surface-alt);
      color: var(--text);
      border-color: var(--border);
    }}
    .verdict-box {{
      border-radius: 12px;
      padding: 0.9rem 1rem;
      border: 1px solid var(--border-soft);
      background: var(--surface-alt);
      margin-bottom: 0.9rem;
    }}
    .verdict-box.is-available {{
      background: #f0fdf4;
      border-color: var(--ok-border);
    }}
    .verdict-box.is-unavailable {{
      background: #fef2f2;
      border-color: var(--err-border);
    }}
    .verdict-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      flex-wrap: wrap;
      margin-bottom: 0.5rem;
    }}
    .output-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 0.5rem;
      margin: 0.6rem 0;
    }}
    .output-kv {{
      background: var(--surface);
      border: 1px solid var(--border-soft);
      border-radius: 8px;
      padding: 0.45rem 0.65rem;
    }}
    .output-k {{
      display: block;
      font-size: 0.7rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }}
    .output-v {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.85rem;
      font-weight: 700;
    }}
    .slot-list {{
      list-style: none;
      margin: 0.5rem 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}
    .slot-chip {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.3rem 0.6rem;
      font-size: 0.82rem;
      font-weight: 600;
    }}
    .presets-section {{
      margin-top: 1rem;
      padding-top: 0.85rem;
      border-top: 1px solid var(--border-soft);
    }}
    .catalog-section {{
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }}
    .catalog-grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 0.75rem;
    }}
    .room-card {{
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }}
    .room-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.5rem;
      flex-wrap: wrap;
    }}
    .room-title {{ margin: 0; font-size: 1rem; }}
    .room-meta {{ margin: 0; font-size: 0.8125rem; color: var(--muted); }}
    .badge {{
      display: inline-block;
      padding: 0.25rem 0.65rem;
      border-radius: 999px;
      font-size: 0.8125rem;
      font-weight: 700;
    }}
    .badge-available {{ background: var(--ok-bg); color: var(--ok-text); }}
    .badge-unavailable {{ background: var(--err-bg); color: var(--err-text); }}
    .feedback {{ margin: 0; font-size: 0.9rem; }}
    .equipment, .schedule {{ margin: 0; font-size: 0.8125rem; color: var(--muted); }}
    @media (min-width: 840px) {{
      body {{ padding: 1.75rem; }}
      .container {{ max-width: 1040px; gap: 1.25rem; }}
      .workspace-grid {{
        grid-template-columns: minmax(340px, 430px) minmax(0, 1fr);
      }}
      .catalog-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
    }}
  </style>
  <script src="booking_rules.js" defer></script>
  <script src="app.js" defer></script>
</head>
<body>
  <main class="container">
    <header class="page-header">
      <p class="eyebrow">Smart Campus · Code-Based Prototype (Fictional Data Only)</p>
      <h1>Smart Campus Room Availability Checker</h1>
      <p class="summary">
        Room: <strong>{r101_meta}</strong> ·
        Current time (now): <strong>{now_text}m ({now_hhmm})</strong> ·
        Static preview slot: <strong>{start_text}–{end_text}m</strong>
      </p>
    </header>

    <section class="workspace-grid" aria-label="Interactive Room Availability Checker">
      <section class="panel" aria-labelledby="form-heading">
        <h2 id="form-heading">Check Room R-101 Availability</h2>
        <form id="checker-form" novalidate>
          <div class="field">
            <label for="start-time">Start time (must be after 08:00)</label>
            <input id="start-time" name="startTime" type="time" value="10:00" required />
            <p class="field-hint">AC1: Must be strictly after current time 08:00 (24h HH:MM).</p>
          </div>

          <div class="field">
            <label for="duration-minutes">Duration (minutes, 1–120)</label>
            <input id="duration-minutes" name="durationMinutes" type="number" min="1" max="120" step="1" value="60" required />
            <div class="chip-row" aria-label="Quick duration choices">
              <button type="button" class="chip-btn" data-duration-chip="30">30 min</button>
              <button type="button" class="chip-btn" data-duration-chip="60">60 min</button>
              <button type="button" class="chip-btn" data-duration-chip="90">90 min</button>
              <button type="button" class="chip-btn" data-duration-chip="120">120 min</button>
            </div>
            <p class="field-hint">AC2: Must be greater than 0 and at most 120 minutes.</p>
          </div>

          <div class="toggle-row">
            <label class="toggle-label" for="room-blocked">
              <input id="room-blocked" name="roomBlocked" type="checkbox" />
              Room blocked (maintenance / closure)
            </label>
            <span id="blocked-state-pill" class="state-pill state-open">false (Open)</span>
          </div>

          <div class="actions">
            <button type="submit" class="btn-primary">Check Availability</button>
            <button type="button" id="reset-btn" class="btn-secondary">Reset</button>
          </div>
        </form>

        <div class="presets-section">
          <p class="field-hint"><strong>Quick Test Presets (T1–T8):</strong></p>
          <div id="preset-buttons" class="chip-row"></div>
        </div>
      </section>

      <section class="panel" aria-labelledby="result-heading">
        <h2 id="result-heading">Availability Decision &amp; Schedule</h2>
        <div id="verdict-card" class="verdict-box is-available" role="region" aria-live="polite">
          <div class="verdict-top">
            <span id="verdict-badge" class="badge badge-available" role="status">Available</span>
            <span id="output-window" class="summary">10:00–11:00 (60 min) vs now 08:00</span>
          </div>
          <p id="output-message" class="feedback">Available: Slot 10:00–11:00 (60 min) is open for booking.</p>
          <div class="output-grid">
            <div class="output-kv">
              <span class="output-k">is_available (bool)</span>
              <span id="output-boolean" class="output-v">true</span>
            </div>
            <div class="output-kv">
              <span class="output-k">reason_code</span>
              <span id="output-code" class="output-v">AVAILABLE</span>
            </div>
          </div>
        </div>

        <div>
          <p class="summary"><strong>R-101 Existing Bookings (Read-Only):</strong></p>
          <ul id="r101-schedule-list" class="slot-list">
            <li class="slot-chip">09:00–10:00</li>
            <li class="slot-chip">11:00–12:00</li>
            <li class="slot-chip">14:00–15:30</li>
          </ul>
          <p id="immutability-note" class="field-hint">Existing bookings unchanged (3 intervals): {r101_schedule}</p>
          <p class="equipment"><strong>Equipment:</strong> {r101_equip}</p>
        </div>
      </section>
    </section>

    <section class="catalog-section" aria-labelledby="catalog-heading">
      <h2 id="catalog-heading">Static Catalog Snapshot ({start_text}–{end_text}m)</h2>
      <div class="catalog-grid">
        {cards_joined}
      </div>
    </section>
  </main>
</body>
</html>"""


def _parse_cli_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smart Campus Room Availability Checker (CLI & static HTML generator)."
    )
    parser.add_argument(
        "--room",
        default="R-101",
        help="Room ID to check when --start and --duration are supplied (default: R-101).",
    )
    parser.add_argument(
        "--start",
        help="Start time in HH:MM format (e.g. 10:00) for a direct availability check.",
    )
    parser.add_argument(
        "--duration",
        type=int,
        help="Duration in minutes (1-120) for a direct availability check.",
    )
    parser.add_argument(
        "--now",
        default="08:00",
        help="Simulated current time in HH:MM format (default: 08:00).",
    )
    parser.add_argument(
        "--blocked",
        action="store_true",
        help="Treat the room as blocked during the direct CLI check.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli_args()
    if args.start is not None or args.duration is not None:
        if args.start is None or args.duration is None:
            raise SystemExit("Both --start and --duration are required for a direct CLI check.")
        target_room = get_room_by_id(args.room)
        if target_room is None:
            raise SystemExit(f"Unknown room ID: {args.room}")
        ev = evaluate_room_by_duration(
            target_room,
            start=args.start,
            duration=args.duration,
            now=args.now,
            blocked_override=True if args.blocked else None,
        )
        print(f"is_available={ev.result.is_available} | code={ev.result.code}")
        print(format_room_card_text(ev))
    else:
        output_path = Path(__file__).with_name("index.html")
        output_path.write_text(render_mobile_html(start=600, end=660, now=DEFAULT_NOW), encoding="utf-8")
        for ev in filter_rooms_by_availability(start=600, end=660, now=DEFAULT_NOW):
            print(format_room_card_text(ev))
            print("-" * 60)
        print(f"Saved responsive HTML app to {output_path}")

