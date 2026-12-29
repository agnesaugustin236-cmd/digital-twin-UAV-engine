from pathlib import Path
import pandas as pd


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# C-MAPSS COLUMN NAMES
# ============================================================

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"operating_setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)


# ============================================================
# LOAD DATA
# ============================================================

def load_train_file(filename: str) -> pd.DataFrame:
    path = RAW_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        engine="python",
    )

    return df


# ============================================================
# ADD RUL
# ============================================================

def add_rul(df: pd.DataFrame) -> pd.DataFrame:
    max_cycle = df.groupby("unit_id")["cycle"].transform("max")

    df = df.copy()

    df["RUL"] = max_cycle - df["cycle"]

    return df


# ============================================================
# MAIN PROCESSING
# ============================================================

def main() -> None:

    print("Loading NASA C-MAPSS FD001...")

    train_df = load_train_file("train_FD001.txt")

    train_df = add_rul(train_df)

    output_path = PROCESSED_DIR / "train_FD001_processed.csv"

    train_df.to_csv(
        output_path,
        index=False,
    )

    print("Processing completed.")
    print(f"Rows: {len(train_df)}")
    print(f"Columns: {len(train_df.columns)}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()