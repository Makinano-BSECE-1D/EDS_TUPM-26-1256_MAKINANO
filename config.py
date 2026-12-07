"""Project settings. Change the topic, filter and column names here, not in the code."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"
STATIC_OUT = OUT_DIR / "static"
ANIM_OUT = OUT_DIR / "animations"
TABLE_OUT = OUT_DIR / "tables"

TOPIC_ID = "AIM-03"
PROJECT_TITLE = "Thermal Overload Analysis of Industrial Machines"
DATASET_NAME = "Smart Manufacturing IIoT Operations Data (Kaggle, Colabsss)"
DATASET_URL = "https://www.kaggle.com/datasets/colabsss/smart-manufacturing-iiot-operations-data"
DATASET_LICENSE = "CC0: Public Domain"
DATASET_NOTE = "The dataset card does not state how the records were generated; regular 10-minute timestamps suggest simulated data, so results are read with caution."

DATA_FILE = None

TIME_COL = "timestamp"
ID_COL = "machine_id"
TEMP_COL = "temperature_c"        
CURRENT_COL = "motor_current_amp" 
LOAD_COL = "load_percent"          
GROUP_COL = "operation_state"      

NUMERIC_COLS = [TEMP_COL, CURRENT_COL, LOAD_COL]
TEXT_COLS = [ID_COL, "machine_type", "shift_type", GROUP_COL]
REQUIRED_COLUMNS = [TIME_COL, ID_COL, "machine_type", "shift_type",
                    TEMP_COL, CURRENT_COL, LOAD_COL, GROUP_COL]

UNITS = {TEMP_COL: "°C", CURRENT_COL: "A", LOAD_COL: "%"}

FILTER = {
    "machine_type": "Industrial_Pump",
    "shift_type": ["Evening", "Night"],
}
DATE_START = None   
DATE_END = None     

GROUPS = ("Normal", "Overload")

DDOF = 1  

VALID_RANGES = {TEMP_COL: (-50.0, 300.0), CURRENT_COL: (0.0, None), LOAD_COL: (0.0, 100.0)}