# notification_manager.py for Whatsapp notifications
from __future__ import annotations

import os
from typing import List, Optional

import pandas as pd
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()

# Whatapp supports long messages up to ~1600 chars; keeping chunks avoids huge single payloads.
MAX_WA_LEN = 1500  # keep a little buffer under 1600


def _chunk_text(text: str, max_len: int = MAX_WA_LEN) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= max_len:
        return [text]
    return [text[i: i + max_len] for i in range(0, len(text), max_len)]


def _normalize_plate_series(df, col: str = "Plate"):
    """
    2-line cleanup( plus one helper line to avoid pandas warning):
    -strip spaces
    -convert blanks/'nan'/'none' to NA
    """

    df[col] = df[col].astype("string").str.strip()
    df.loc[df[col].isna() | (df[col].str.lower().isin(["", "nan", "none"])), col] = pd.NA
    return df


def format_new_rows_whatsapp(df_new, pre_cleaned_plate: bool = False) -> str:
    """
    df_new columns: ID, Starting date, Plate, PT1 amount
    Args:
            pre_cleaned_plate: if True, assumes plate column is already cleaned
    """
    df_new = df_new.copy()
    if not pre_cleaned_plate:
        df_new = _normalize_plate_series(df_new, "Plate")

    # Money cleanup (handles " $25.00 ")
    amounts = (
        df_new["PT1 amount"]
        .astype(str)
        .str.strip()
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
    )

    df_new["PT1_amount_num"] = pd.to_numeric(amounts, errors="coerce").fillna(0)

    total_rows = len(df_new)
    total_amount = df_new["PT1_amount_num"].sum()

    lines = []   # Initialize empty list!
    lines.append(f"New reservations: {total_rows}")
    lines.append(f"Total PT1 amount: ${total_amount:.2f}")
    lines.append("")  # spacer

    # Per-row details
    for _, r in df_new.iterrows():
        rid = str(r["ID"])
        dt = str(r["Starting date"])
        plate = "" if pd.isna(r["Plate"]) else str(r["Plate"])
        amt = str(r["PT1 amount"]).strip()
        # Ensure $ prefix for display
        amt_disp = amt if amt.startswith("$") else f"${amt}"
        lines.append((f"{rid} | {dt} | {plate}  |{amt_disp}"))

    return "\n".join(lines)


def send_whatsapp(body: str) -> Optional[List[str]]:
    """
    Sends one or more Whatsapp messages (chunked). Returns list of message SIDs if sent.
    """
    enabled = os.getenv("WHATSAPP_ENABLED", "false").lower() == "true"
    if not enabled:
        print("📵 WHATSAPP  not sent (WHATSAPP_ENABLED=false).")
        return None

    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_wa_number = os.getenv("TWILIO_WHATSAPP_NUMBER")
    to_number = os.getenv("WHATSAPP_TO_NUMBER")

    missing = [k for k, v in [
        ("TWILIO_ACCOUNT_SID", account_sid),
        ("TWILIO_AUTH_TOKEN", auth_token),
        ("TWILIO_WHATSAPP_NUMBER", twilio_wa_number),
        ("WHATSAPP_TO_NUMBER", to_number),
    ] if not v]

    if missing:
        raise RuntimeError( f"Missing  env vars  for WHATSAPP: {missing}")

    client = Client(account_sid, auth_token)

    parts = _chunk_text(body)
    if not parts:
        print("ℹ️ Whatsapp not sent(empty body).")
        return None

    sids: List[str] = []
    for part in parts:
        msg = client.messages.create(
            from_=f"whatsapp:{twilio_wa_number}",
            to=f"whatsapp:{to_number}",
            body=part,
        )
        sids.append(msg.sid)

    print(f"📨 Whatsapp  sent ({len(sids)} part(s)).")
    return sids
