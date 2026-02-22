# app.py
import pandas as pd
from pathlib import Path
import shutil
import traceback
from dotenv import load_dotenv
from parser import parse_file
from db import init_db, insert_new_from_dataframe
from decimal import Decimal
from notification_manager import format_new_rows_whatsapp, send_whatsapp
import os
load_dotenv()

# Create directory paths for the xlsx files according to status
ROOT = Path(__file__).parent
INBOX = ROOT / "downloads" / "inbox"            # Where files are placed for processing
PROCESSED = ROOT / "downloads" / "processed"    # Successfully  processed files
FAILED = ROOT / "downloads" / "failed"          # Files that cause errors go here

print(f"📁 Root directory: {ROOT}")  # DEBUG
print(f"📂 Inbox: {INBOX}")  # DEBUG
print(f"📂 Processed: {PROCESSED}")  # DEBUG
print(f"📂 Failed: {FAILED}")  # DEBUG


# ===========CONFIGURATION ===========

SUPPORTED_EXT = {".xls", ".xlsx", ".csv"}  # File types that can be processed



from parser import parse_file

# Date range for filtering
DATE_FROM = os.getenv("DATE_FROM")
DATE_TO = os.getenv("DATE_TO")
# Columns we care about( exact match in  Excel/CSV files)
INTERESTING_COLS = ["ID", "Starting date", "Plate", "PT1 amount"]


def ensure_dirs():
    """Create necessary directories if they don't exist"""
    print(" 🔧 Ensuring Directories exist...")
    INBOX.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    FAILED.mkdir(parents=True, exist_ok=True)
    print(" ✅ Directories ready")
def process_file(file_path: Path) -> None:
    """
        Process a single file:
        1. Parse and filter by date
        2. Insert new records into database
        3. Send WhatsApp notification if new records found
        4. Print summary
    """

    print(f"\n🔄 Processing file: {file_path.name}")  # DEBUG
    print(f"   File size: {file_path.stat().st_size} bytes")  # DEBUG
    print(f"   Date filter: {DATE_FROM} → {DATE_TO}")  # DEBUG


    # ============= PARSE AND FILTER  ==============
    result = parse_file(file_path, date_from=DATE_FROM, date_to=DATE_TO)

    print(f" total rows in file: {len(result.df_all)}")  # DEBUG
    print(f" Rows after date filter: {len(result.df_filtered)}") # DEBUG

    # ====== VALIDATE COLUMNS ==================
    missing = [c for c in INTERESTING_COLS if c not in result.df_all.columns]
    if missing:
        error_msg = f"Missing expected columns: {missing}. Found: {list(result.df_all.columns)}"
        print(f"❌{error_msg}")  # DEBUG
        raise ValueError(error_msg)

    print(f"✅ All required columns present") # DEBUG

    # =========== EXTRACT RELEVANT DATA ==========

    df_interest = result.df_filtered[INTERESTING_COLS].copy()
    print(f" 📊 Extracted {len(df_interest)} rows with columns: {INTERESTING_COLS}")  # DEBUG

    # ======= INSERT INTO DATABASE ===========
    inserted_count, df_new = insert_new_from_dataframe(df_interest, source_file=file_path.name)


    print(f"🕒 Using date column: {result.date_col}")
    print(f"🔎 Filter range: {DATE_FROM} → {DATE_TO}")
    print(f"✅ Rows in file: {len(result.df_all)}")
    print(f"⭐ Rows in range: {len(result.df_filtered)}")
    print(f"🧠 New rows inserted: {inserted_count}")

    # ============ PROCESS NEW RECORDS =========
    if inserted_count > 0:
        # Clean plate data for display ( doesn't affect database)
        df_new = df_new.copy()
        df_new["Plate"] = df_new["Plate"].astype("string").str.strip()
        df_new.loc[
            df_new["Plate"].isna() | (df_new["Plate"].str.lower().isin(["", "nan", "none"])),
            "Plate"
        ] = pd.NA
        print("\n=== NEW DATA INSERTED (printed only once) ===")
        print(df_new.to_string(index=False))
        print("=== END NEW DATA ===\n")
        print_new_rows_summary(df_new)

        # ========= SEND WHATSAPP NOTIFICATION =======
        print(" Preparing WhatsApp notification...")  # DEBUG
        wa_body = format_new_rows_whatsapp(df_new, pre_cleaned_plate=True)
        print(f" WhatApp message length : {len(wa_body)} characters") # DEBUG

        try:
            send_whatsapp(wa_body)
        except Exception as e:
            print(f"⚠️ Whatsapp failed (but data was processed & saved): {e}")

            print(traceback.format_exc())  # DEBUG   show fill error
        else:
            print(" ✅ WhatsApp sent")
    else:
        print(" No new records to process")

def move_safely(src: Path, dst_dir: Path) -> Path:
    dst = dst_dir / src.name
    # avoid overwriting by adding suffix if needed
    if dst.exists():
        dst = dst_dir / f"{src.stem}_{src.stat().st_mtime_ns}{src.suffix}"
    shutil.move(str(src), str(dst))
    return dst

def print_new_rows_summary(df_new):
    """
    df_new includes: ID, Starting date, Plate, PT1 amount
    Prints:
      - total rows
      - total amount
      - totals by plate
    """
    if df_new is None or df_new.empty:
        return

    # Clean PT1 amount into a numeric column (handles " $25.00 ")
    amounts = (
        df_new["PT1 amount"]
        .astype(str)
        .str.strip()
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
    )

    # Convert safely to numeric; invalid -> NaN
    df_new = df_new.copy()
    df_new["PT1_amount_num"] = pd.to_numeric(amounts, errors="coerce").fillna(0)

    total_rows = len(df_new)
    total_amount = df_new["PT1_amount_num"].sum()

    print("=== NEW DATA SUMMARY ===")
    print(f"New rows inserted: {total_rows}")
    print(f"Total PT1 amount: {total_amount:.2f}")

    # By-plate breakdown
    by_plate = (
        df_new.groupby("Plate", dropna=False)["PT1_amount_num"]
        .agg(count="size", total="sum")
        .reset_index()
        .sort_values(["total", "count"], ascending=False)
    )

    print("\nBy Plate:")
    print(by_plate.to_string(index=False))
    print("=== END SUMMARY ===\n")

def main():
    ensure_dirs()
    init_db()

    files = sorted([p for p in INBOX.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXT])
    if not files:
        print("No files in inbox.")
        return

    for f in files:
        try:
            process_file(f)
            moved_to = move_safely(f, PROCESSED)
            print(f"📦 Moved to processed: {moved_to.name}\n")
        except Exception:
            print(f"❌ Failed processing: {f.name}")
            print(traceback.format_exc())
            moved_to = move_safely(f, FAILED)
            print(f"🧯 Moved to failed: {moved_to.name}\n")

if __name__ == "__main__":
    main()