# Smart Campus Room Availability Checker (Practice #13)

This project is a small room availability checker for Smart Campus. It has a Python backend (`booking.py`, `filtering.py`, `rooms_data.py`, `ui.py`) and a static web app (`index.html`, `booking_rules.js`, `app.js`). All room data and bookings are fictional.

## Requirements
- Python 3.10 or higher (uses only the Python standard library)
- Node.js 18 or higher (optional, used to run JavaScript rules tests)

## Setup
1. Clone this repository:
   ```bash
   git clone https://github.com/Ad1let1/smart-campus-practice13.git
   cd smart-campus-practice13
   ```
2. Open `index.html` in any web browser to use the interactive page, or run the Python CLI below.

## Run the App
Generate `index.html` and print the room list:
```bash
python3 ui.py
```

Check Room `R-101` from the command line:
```bash
python3 ui.py --start 12:30 --duration 60
python3 ui.py --start 15:30 --duration 121
```

## Run Tests
Run all Python and JavaScript automated tests:
```bash
python3 -m py_compile booking.py filtering.py rooms_data.py ui.py test_booking.py
python3 -m unittest test_booking.py -v
node test_js_rules.js
```

## Project Files
- `booking.py`: Main booking validation rules (AC1–AC6).
- `filtering.py`: Room filtering by capacity, equipment, and availability.
- `rooms_data.py`: Fictional catalog of 4 rooms (`R-101`, `R-204`, `R-110`, `R-302`).
- `ui.py`: CLI runner and HTML generator for `index.html`.
- `booking_rules.js` & `app.js`: Browser rules engine and safe DOM UI script.
- `index.html`: Static web page for testing room availability (works on GitHub Pages).
- `test_booking.py`: Python unit tests.
- `test_js_rules.js`: JavaScript parity and input validation tests.
