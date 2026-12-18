import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from app.classification.families import family
from app.classification.model import BENIGN, Classifier, fit_classifier
from app.evaluation.metrics import binary_metrics, multiclass_metrics
from app.preprocessing.pipeline import processed_dir


def _evaluate(clf: Classifier, df: pd.DataFrame, classes: list[str]) -> tuple[dict, np.ndarray, np.ndarray]:
    proba, pred = clf.predict(df)
    true = df["label"].map(family).to_numpy()
    m = multiclass_metrics(true, pred, classes)
    attack_p = 1 - proba[:, clf.classes.index(BENIGN)] if BENIGN in clf.classes else proba.max(axis=1)
    is_attack = (true != BENIGN).astype(int)
    m["attack_vs_benign"] = binary_metrics(is_attack, attack_p, 0.5)
    # where each true label ended up: shows how attacks the model never saw get named
    m["predicted_as"] = {str(lab): {str(k): int(v) for k, v in pd.Series(pred[df["label"].to_numpy() == lab]).value_counts().items()}
                         for lab in df["label"].unique()}
    return m, proba, pred


def train_and_evaluate(dataset_id: int) -> tuple[dict, dict, str]:
    d = processed_dir(dataset_id)
    train = pd.read_csv(d / "train.csv.gz")
    val_clf, val_params, valid = fit_classifier(train, holdout=True)  # judged on held-out rows of the same period
    clf, params, _ = fit_classifier(train, holdout=False)  # the saved model: all of the training period
    params["validation_rows"] = val_params["validation_rows"]
    test = pd.read_csv(d / "test.csv.gz")  # opened only after both models are fitted
    classes = sorted(set(clf.classes) | set(valid["label"].map(family)) | set(test["label"].map(family)))

    val_m, _, _ = _evaluate(val_clf, valid, classes)
    test_m, proba, pred = _evaluate(clf, test, classes)
    trained_on = set(clf.classes)
    test_m["unseen_in_training"] = sorted(set(test["label"].map(family)) - trained_on)
    importance = sorted(zip(clf.features, clf.model.feature_importances_), key=lambda t: -t[1])
    metrics = {"validation": val_m, "test": test_m,
               "feature_importance": [{"feature": f, "importance": float(i)} for f, i in importance]}

    joblib.dump(clf, d / "classifier.joblib")  # loaded only by this app, from a path it built itself
    out = pd.DataFrame({"pred": pred, "confidence": proba.max(axis=1).astype("float32"),
                        "p_attack": (1 - proba[:, clf.classes.index(BENIGN)]).astype("float32") if BENIGN in clf.classes else 0.0})
    out.to_csv(d / "test_predictions.csv.gz", index=False)
    return params, metrics, "classifier.joblib"


def load(dataset_id: int) -> tuple[Classifier, pd.DataFrame, pd.DataFrame]:
    d = processed_dir(dataset_id)
    return joblib.load(d / "classifier.joblib"), pd.read_csv(d / "test.csv.gz"), pd.read_csv(d / "test_predictions.csv.gz")
