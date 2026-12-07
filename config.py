"""Project settings. Change the topic, filter and column names here, not in the code."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"
STATIC_OUT = OUT_DIR / "static"
ANIM_OUT = OUT_DIR / "animations"
TABLE_OUT = OUT_DIR / "tables"

# ---- Project identity -------------------------------------------------------
TOPIC_ID = "AIM-03"
PROJECT_TITLE = "Thermal Overload Analysis of Industrial Machines"
DATASET_NAME = "Smart Manufacturing IIoT Operations Data (Kaggle, Colabsss)"
DATASET_URL = "https://www.kaggle.com/datasets/colabsss/smart-manufacturing-iiot-operations-data"
DATASET_LICENSE = "CC0: Public Domain"
DATASET_NOTE = "The dataset card does not state how the records were generated; regular 10-minute timestamps suggest simulated data, so results are read with caution."

# ---- Data file ---------------------------------------------------------------
# None = use the first .csv found in data/. Or set e.g. "data/my_file.csv".
DATA_FILE = None

# ---- Column names (must match the CSV header) -------------------------------
TIME_COL = "timestamp"
ID_COL = "machine_id"
TEMP_COL = "temperature_c"        # machine operating temperature, degrees Celsius
CURRENT_COL = "motor_current_amp"  # motor current, amperes
LOAD_COL = "load_percent"          # machine load, percent
GROUP_COL = "operation_state"      # labelled outcome: Normal / Warning / Overload / Fault

NUMERIC_COLS = [TEMP_COL, CURRENT_COL, LOAD_COL]
TEXT_COLS = [ID_COL, "machine_type", "shift_type", GROUP_COL]
REQUIRED_COLUMNS = [TIME_COL, ID_COL, "machine_type", "shift_type",
                    TEMP_COL, CURRENT_COL, LOAD_COL, GROUP_COL]

UNITS = {TEMP_COL: "°C", CURRENT_COL: "A", LOAD_COL: "%"}

# ---- Unique filter (applied in this order; each condition is logged) --------
# Edit these to your approved filter. A value can be one item or a list.
FILTER = {
    "machine_type": "Industrial_Pump",
    "shift_type": ["Evening", "Night"],
}
DATE_START = None   # e.g. "2024-01-15"  (None = no lower limit)
DATE_END = None     # e.g. "2024-03-15"  (None = no upper limit)

# ---- Comparison groups -------------------------------------------------------
GROUPS = ("Normal", "Overload")

# ---- Statistics --------------------------------------------------------------
DDOF = 1  # 1 = sample variance / standard deviation (data treated as a sample)

# Physical plausibility limits used to flag invalid values (documented in README)
VALID_RANGES = {TEMP_COL: (-50.0, 300.0), CURRENT_COL: (0.0, None), LOAD_COL: (0.0, 100.0)}