# Overload Watch: Thermal Overload Analysis of Industrial Machines

Engineering Data Analytics Web Application, Computer Programming 1 Final Project (AY 2026-2027).

- **Student:** Makinano, TUPM-26-1256
- **Topic ID:** AIM-03, Pillar 6 AI and Predictive Maintenance, Thermal Overload Prediction
- **Dataset:** Smart Manufacturing IIoT Operations Data (Kaggle, Colabsss), [(https://www.kaggle.com/datasets/colabsss/smart-manufacturing-iiot-operations-data)]
- **License:** CC0: Public Domain. The dataset card does not state how the records were generated; the regular timestamp pattern suggests simulation, which is noted in the app and the paper.
- **Variables:** `temperature_c` (°C), `motor_current_amp` (A), `load_percent` (%), `operation_state` (Normal / Warning / Overload / Fault), plus `timestamp`, `machine_id`, `machine_type`, `shift_type`.
- **Unique filter:** `machine_type = Industrial_Pump` and `shift_type` in (Evening, Night). Change it in `config.py` to the instructor-approved filter.
- **Comparison groups:** Normal vs Overload (`operation_state`). Labels are used as given; no overload forecast is claimed.

## Components retained from Activity 10
Flask structure, `models.py` (User model), `forms.py` (validated forms), Flask-WTF CSRF protection, Flask-SQLAlchemy with SQLite, Flask-Login sessions, password hashing, protected routes, and the shared `base.html` layout.

## New in the final project
Animated Sign In / Sign Up / Sign Out pages, the `analysis/` pipeline, a protected research dashboard, 3 static graphs, 2 playable animations, and access-controlled output files.

## Setup
1. Install Python 3.10 or newer.
2. Create and activate a virtual environment:
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Download the dataset CSV from the Kaggle link above (CC0, redistribution allowed) and put it in `data/`. The app uses the first `.csv` in that folder.
5. Set a secret key (used to sign sessions):
   - Windows (PowerShell): `$env:SECRET_KEY = "put-a-long-random-string-here"`
   - macOS/Linux: `export SECRET_KEY="put-a-long-random-string-here"`
   Without it, a random key is made at start-up and everyone is signed out on every restart.
6. The database is created automatically on first launch at `instance/users.db`. It is excluded from Git.

## Launch
`python app.py`, then open http://127.0.0.1:5000

## Using the app
1. **Account registration:** open Sign Up, create an account, then follow the link to Sign In.
2. **Analysis regeneration:** on the dashboard select **Run analysis** (or **Refresh results**). This runs the full pipeline on the CSV and replaces all outputs. `python main.py` runs the same pipeline without the web app.
3. **Visualization playback:** the two animations are on the dashboard. Use Play and Pause under each plot, or drag the week slider.
4. **Sign out:** the Sign Out button shows a confirmation page with a link back to Sign In. Opening the dashboard URL afterwards asks you to sign in again.

## Pipeline stages (`analysis/pipeline.py`)
1. **Load**: read the CSV and verify the required columns.
2. **Standardize**: convert numbers and dates; conversion failures are counted (units are already °C, A, %).
3. **Filter**: apply the unique filter; rows kept after each condition are shown on the dashboard.
4. **Clean**: drop rows missing a key variable (no imputation), remove exact duplicate records, remove physically impossible values (limits in `config.py`). Outliers are flagged by the IQR rule and **not** removed.
5. **Analyze**: NumPy for mean, median, standard deviation, variance (`ddof=1`, sample), skewness (Fisher-Pearson g1), range, IQR, IQR outliers, Pearson r, and group comparison.
6. **Visualize**: 3 static graphs (histogram, boxplot, scatter) and 2 Plotly animations (cumulative scatter by week, weekly mean temperature).
7. **Present**: the protected dashboard shows results next to their interpretation.
8. **Export**: `outputs/static/`, `outputs/animations/`, `outputs/tables/` (cleaned data, statistics, group comparison, cleaning summary JSON).

## Known limitations
- The dataset card does not document how the records were generated, and the regular timestamps suggest simulation, so findings describe this dataset only.
- `temperature_c` is the machine operating temperature, not a direct motor winding temperature.
- Records come from many machines in random order (about 40 rows per machine), so animations show the fleet over time, not one machine continuously.
- Pearson r measures linear association only and does not show causation.
- Weekly animation frames depend on the filtered subset covering at least 2 weeks.
- Generated PNG/HTML outputs are rebuilt by Run analysis.