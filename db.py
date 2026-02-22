# db.py
from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Iterable, List, Optional, Set, Tuple
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import DateTime, Numeric, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from typing import Tuple
load_dotenv()

###
DATABASE_URL = os.getenv("DATABASE_URL")


from pathlib import Path

if DATABASE_URL.startswith("sqlite:///"):
    db_path = DATABASE_URL.replace("sqlite:///", "", 1)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, future=True)


class Base(DeclarativeBase):
    pass


class ParkingRecord(Base):
    __tablename__ = "parking_records"

    # Your Excel "ID" is the natural unique key, so we use it as PRIMARY KEY.
    id: Mapped[str] = mapped_column(String, primary_key=True)

    starting_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    plate: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    pt1_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)

    source_file: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
def init_db() -> None:
    Base.metadata.create_all(engine)


def _to_decimal(val) -> Optional[Decimal]:
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s.lower() == "nan":
        return None
    # remove $ and commas if present
    s = s.replace("$", "").replace(",", "")
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def existing_ids(session: Session, ids: Iterable[str]) -> Set[str]:
    ids = [str(x) for x in ids if str(x).strip() != ""]
    if not ids:
        return set()
    stmt = select(ParkingRecord.id).where(ParkingRecord.id.in_(ids))
    return set(session.execute(stmt).scalars().all())


def insert_new_from_dataframe(df, source_file: str) -> Tuple[int, pd.DataFrame]:
    """
    Given a pandas df that contains columns:
      "ID", "Starting date", "Plate", "PT1 amount"
    Inserts only rows whose ID is not already in DB.

    Returns: (inserted_count, df_new_only)
    """

    required = ["ID", "Starting date", "Plate", "PT1 amount"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"DB insert expected columns {required}, missing: {missing}")

    # Ensure IDs are strings
    ids = df["ID"].astype(str).str.strip()

    with SessionLocal() as session:
        already = existing_ids(session, ids.tolist())

        mask_new = ~ids.isin(already)
        df_new = df.loc[mask_new].copy()

        if df_new.empty:
            return 0, df_new

        records: List[ParkingRecord] = []
        for _, row in df_new.iterrows():
            rec = ParkingRecord(
                id=str(row["ID"]).strip(),
                starting_date=pd.to_datetime(row["Starting date"]).to_pydatetime(),
                plate=None if pd.isna(row["Plate"]) else str(row["Plate"]).strip(),
                pt1_amount=_to_decimal(row["PT1 amount"]),
                source_file=source_file,
            )
            records.append(rec)

        session.add_all(records)
        session.commit()

        return len(records), df_new