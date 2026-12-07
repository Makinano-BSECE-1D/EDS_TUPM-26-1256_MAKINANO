"""Optional pipeline runner: python main.py  (runs the analysis without the web app)."""
from analysis.pipeline import PipelineError, run_pipeline

if __name__ == "__main__":
    try:
        s = run_pipeline()
        print(f"Done. {s['rows_loaded']} rows loaded, {s['rows_analyzed']} analyzed.")
        print("Outputs saved in outputs/static, outputs/animations and outputs/tables.")
    except PipelineError as exc:
        print("Pipeline error:", exc)