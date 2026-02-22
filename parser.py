# parser.py
from dataclasses import dataclass
from pathlib import Path
import pandas as pd

@dataclass
class ParseResult:

    """ Container for parsed file results"""
    df_all: pd.DataFrame        # Complete unfiltered dataframe
    df_filtered: pd.DataFrame   # Dataframe filtering by date range
    date_col: str               # Name of the date column used

def load_dataframe(file_path: Path) -> pd.DataFrame:
    """Load  Excel  or CSV file into Pandas Dataframe
    Args:
        file_path: Path to the file to load

    Returns:
        DataFrame containing the file contents

    Raises:
        ValueError: If file type is not supported
    """
    suffix = file_path.suffix.lower()
    # Note only:  supports .xlsx,, not .xls (old Excel format)
    if suffix == ".xlsx":
        # Note openpyxl engine required for .xlxs files
        return pd.read_excel(file_path, engine="openpyxl")
    elif suffix == ".csv":
        return pd.read_csv(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

def filter_by_date_range(
    df: pd.DataFrame,
    date_col: str,
    date_from: str,
    date_to: str,
) -> pd.DataFrame:
    """ Filter DataFrame by date range
    Args:
        df: Input DataFrame
        date_col: Name of column containing dates
        date_from: Start date string (any pandas-recognized format)
        date_to: End date string (any pandas-recognized format)

    Returns:
        DataFrame filtered to rows where date_col is between date_from and date_to
        """
    # Note: Created copy to avoid modifying original DataFrame
    d = df.copy()
    print(f"Filtering {len(d)} rows by date range...")

    #  From this specific  format example: "8/22/25 8:00"
    # That corresponds to: month/day/two-digit-year hour:minute
    d[date_col] = pd.to_datetime(d[date_col], format="%m/%d/%y %H:%M", errors="coerce")
    # Drops rows where date conversion failed or have NA
    rows_before = len(d)
    d = d.dropna(subset=[date_col])
    rows_after = len(d)
    dropped = rows_before - rows_after
    print(f"Dropped{dropped} rows with invalid dates")

    # Note: Converts input date strings to pandas datetime
    # This accepts ISO inputs like "2025-08-01" or the same source style.
    start = pd.to_datetime(date_from)
    end = pd.to_datetime(date_to)

    if start > end:
        raise ValueError(f"date_from ({start}) must be <= date_to({end}) ")
    # Note: Inclusive filter ( rows with date exactly equal to boundaries are included
    mask = (d[date_col] >= start) & (d[date_col] <= end)
    return d.loc[mask].copy()

def parse_file(file_path: Path, date_from: str, date_to: str) -> ParseResult:
    """Main function to parse and filter a file

        Args:
            file_path: Path to input file
            date_from: Start date for filtering
            date_to: End date for filtering

        Returns:
            ParseResult containing original and filtered DataFrames
        """

    # Load the raw data
    df_all = load_dataframe(file_path)

    # Hard coded column name
    date_col = "Starting date"
    # Validate column exists before processing
    if date_col not in df_all.columns:
        raise ValueError(f"Expected '{date_col}' column not found. Found: {list(df_all.columns)}")

    # Apply date filter
    df_filtered = filter_by_date_range(df_all, date_col, date_from, date_to)

    # Return results in structured container
    return ParseResult(df_all=df_all, df_filtered=df_filtered, date_col=date_col)