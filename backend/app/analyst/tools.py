"""Read-only views of what the backend has measured. These are the only facts the analyst may use."""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.classification import service as cls_service
from app.database.models import Dataset, ModelRecord
from app.intelligence import engine
from app.preprocessing.stats import traffic_stats

MAX_CHARS = 20_000
_NONE = {"type": "object", "properties": {}, "additionalProperties": False}

TOOLS = [
    {"name": "get_dataset_overview", "description": "Dataset name, size, time span, split method, and label counts for the training and test periods.", "input_schema": _NONE},
    {"name": "get_traffic_stats", "description": "Traffic totals: flows, packets, bytes, duration percentiles, protocols, top ports, label counts.", "input_schema": _NONE},
    {"name": "get_detector_report", "description": "Anomaly detector results measured on held-out data: ROC-AUC, recall, false-positive rate, and the share of each true label it flagged.", "input_schema": _NONE},
    {"name": "get_classifier_report", "description": "Threat classifier results on held-out data: per-category precision and recall, where each true label was predicted, categories never seen in training, and top features.", "input_schema": _NONE},
    {"name": "get_forecast", "description": "Short-term forecast of the suspicious-activity rate with its band, threat level, backtest error against naive baselines, and stated limitations.", "input_schema": _NONE},
    {"name": "get_intelligence_summary", "description": "Counts of flows by severity and category, plus how many the detector flagged that the classifier did not recognise.", "input_schema": _NONE},
    {"name": "get_top_events", "description": "The most severe flows with the reasons they were rated that way and the features that drove the classifier.",
     "input_schema": {"type": "object", "properties": {"min_severity": {"type": "string", "enum": ["medium", "high", "critical"]},
                                                       "limit": {"type": "integer", "minimum": 1, "maximum": 15}},
                      "additionalProperties": False}},
]


def _record(db: Session, dataset_id: int, kind: str) -> ModelRecord | None:
    return db.scalars(select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == kind,
                                                ModelRecord.status == "ready").order_by(ModelRecord.id.desc())).first()


def _missing(what: str) -> dict:
    return {"error": f"Not available: {what} has not been run for this dataset."}


def run_tool(name: str, args: dict, dataset_id: int, db: Session) -> dict:
    ds = db.get(Dataset, dataset_id)
    if ds is None or ds.status != "ready":
        return {"error": "The dataset is not processed yet."}
    if name == "get_dataset_overview":
        s = ds.summary or {}
        return {"name": ds.name, "flows_after_cleaning": ds.rows, "split_basis": s.get("split_basis"),
                "dropped": {k: s.get(k) for k in ("dropped_missing_or_infinite", "dropped_negative_counts", "dropped_duplicates")},
                "train": s.get("train"), "test": s.get("test"), "labels_only_in_test": s.get("labels_only_in_test")}
    if name == "get_traffic_stats":
        t = traffic_stats(dataset_id)
        t.pop("timeline", None)
        return t
    if name == "get_detector_report":
        r = _record(db, dataset_id, "detection")
        return {"metrics": r.metrics, "params": {k: v for k, v in r.params.items() if k != "features"}} if r else _missing("the anomaly detector")
    if name == "get_classifier_report":
        r = _record(db, dataset_id, "classification")
        if not r:
            return _missing("the classifier")
        t, v = r.metrics["test"], r.metrics["validation"]
        keep = lambda m: {k: m[k] for k in ("accuracy", "macro_f1", "per_class", "attack_vs_benign") if k in m}
        return {"validation_same_period": keep(v),
                "test_later_period": {**keep(t), "predicted_as": t["predicted_as"],
                                      "categories_never_seen_in_training": t["unseen_in_training"],
                                      # categories group labels, so a new variant of a known category is not listed above
                                      "individual_labels_never_seen_in_training": (ds.summary or {}).get("labels_only_in_test", [])},
                "top_features": r.metrics["feature_importance"][:8]}
    if name == "get_forecast":
        r = _record(db, dataset_id, "forecasting")
        if not r:
            return _missing("the forecast")
        m = r.metrics
        return {"params": r.params, **{k: m[k] for k in ("forecast", "current", "thresholds", "backtest_mae", "interval", "emerging_windows", "limitations")}}
    if name == "get_intelligence_summary":
        if not (_record(db, dataset_id, "classification") or _record(db, dataset_id, "detection")):
            return _missing("the classifier or the detector")
        fc = _record(db, dataset_id, "forecasting")
        return engine.summary(dataset_id, fc.metrics if fc else None)
    if name == "get_top_events":
        cls, det = _record(db, dataset_id, "classification"), _record(db, dataset_id, "detection")
        if not (cls or det):
            return _missing("the classifier or the detector")
        clf = cls_service.load(dataset_id)[0] if cls else None
        ev = engine.events(dataset_id, args.get("min_severity", "high"), min(int(args.get("limit", 8)), 15),
                           det.metrics.get("threshold") if det else None, clf)
        return {"events": ev}
    return {"error": f"Unknown tool {name}"}


def render(result: dict) -> str:
    text = json.dumps(result, default=str)
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + '..."[truncated]'
