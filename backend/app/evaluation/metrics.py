import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score


def binary_metrics(y_true: np.ndarray, scores: np.ndarray, threshold: float) -> dict:
    """Everything is computed from the arguments, so it can be re-derived from saved scores."""
    y_true = np.asarray(y_true).astype(int)
    pred = (np.asarray(scores) > threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    both = len(set(y_true.tolist())) == 2  # precision, recall and AUC are undefined with one class
    return {
        "accuracy": float((tp + tn) / len(y_true)),
        "precision": float(precision_score(y_true, pred, zero_division=0)) if both else None,
        "recall": float(recall_score(y_true, pred, zero_division=0)) if both else None,
        "f1": float(f1_score(y_true, pred, zero_division=0)) if both else None,
        "false_positive_rate": float(fp / (fp + tn)) if (fp + tn) else None,
        "roc_auc": float(roc_auc_score(y_true, scores)) if both else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "test_rows": int(len(y_true)),
    }


def detection_by_label(labels: np.ndarray, flagged: np.ndarray) -> dict:
    """Share of flows flagged, per label. For BENIGN this is the false-positive rate."""
    labels = np.asarray(labels)
    return {str(k): {"flows": int((labels == k).sum()), "flagged_rate": float(flagged[labels == k].mean())}
            for k in np.unique(labels)}


def multiclass_metrics(y_true, y_pred, classes: list[str]) -> dict:
    """Per-class precision, recall, F1 and support, plus averages and the confusion matrix (rows = true)."""
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support

    p, r, f, support = precision_recall_fscore_support(y_true, y_pred, labels=classes, average=None, zero_division=0)
    per_class = {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i]), "support": int(support[i])}
                 for i, c in enumerate(classes)}
    seen = support > 0  # a class with no true rows has no defined recall, so it is left out of the macro average
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f[seen].mean()) if seen.any() else None,
        "weighted_f1": float((f * support).sum() / support.sum()),
        "per_class": per_class,
        "classes": classes,
        "confusion_matrix": cm.tolist(),
        "rows": int(len(y_true)),
    }
