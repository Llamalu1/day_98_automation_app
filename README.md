🚀 day_98_automation_app
A lightweight Python automation pipeline that processes .xlsx reservation/parking
spreadsheets, filters records within a configurable date-time window, stores
only new entries in a SQLite database (removes duplicates by ID), and optionally sends
a Twilio WhatsApp notification summarizing newly inserted rows.
---
📌 Features
📂 Batch processes Excel files from a folder (in box)
🧠 skips duplicate records by ID
🗓 Filters by date-time range
🗃 Stores data in SQLite
📤 Moves processed/failed files automatically
💬 Optional WhatsApp notifications (Twilio)
🔒 Messaging safety switch via environment variable

## What it does

For every file placed into `downloads/inbox/`, the app:

1. Loads the spreadsheet into a pandas DataFrame
2. Parses the `"Starting date"` column (Excel format like `8/22/25 8:00`)
3. Filters rows between `DATE_FROM` and `DATE_TO`
4. Extracts only these columns:
   - `ID`
   - `Starting date`
   - `Plate`
   - `PT1 amount`
5. Inserts only rows whose `ID` is not already in the database
6. Prints the newly inserted rows (only once)
7. Sends a WhatsApp message with the new rows + a small summary containing the interesting data
8. Moves the file to:
   - `downloads/processed/` on success
   - `downloads/failed/` on errors

## Project Structure

day_98_automation_app/
│
├── app.py
├── parser.py
├── db.py
├── notification_manager.py
├── .env
│
├── instance/
│   └── reservations.db
│
└── downloads/
    ├── inbox/
    ├── processed/
    └── failed/

---
## Reset database

rm instance/reservations.db

## Requirements

- Python 3.10+ 
- Twilio account (optional; only needed for WhatsApp notifications)

---

## Installation

Create and activate a virtual environment, then install dependencies:


git clone https://github.com/Llamalu1/day_98_automation_app.git
```bash
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
pip install -r requirements.txt

''' .env
APP_ENV=dev
DATABASE_URL=sqlite:///instance/reservations.db
DATE_FROM = os.getenv("DATE_FROM", "2025-08-21 08:00")
DATE_TO   = os.getenv("DATE_TO",   "2025-08-23 17:00")
# Twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_WHATSAPP_NUMBER=+14155238886
WHATSAPP_TO_NUMBER=+1234567890

# Safety switch
WHATSAPP_ENABLED=True

====== MESSAGING WITH TWILIO ============
When using the Twilio WhatsApp Sandbox, make sure the destination number has jiuned the sandbox.
Twilio Dashboard --> Explore products --> Messaging --> Try Whatsapp --> Send a whatsApp message 
to +1 415 523 8886  with code join keep-variety or scan QR on mobile. 


# On Success:
   - New rows inserted into database
   - WhatsApp message sent (if enabled)
   - File moved to processed/

# On Error:
   - File moved to failed/
