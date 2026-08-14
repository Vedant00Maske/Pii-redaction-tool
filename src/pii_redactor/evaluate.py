from __future__ import annotations
import json
from collections import defaultdict
from .models import EvaluationResult, PII_TYPES

def overlap(a, b):
    return max(0, min(a[1], b[1]) - max(a[0], b[0]))

def span_f1(pred, gold):
    if not pred and not gold:
        return 1.0
    if not pred or not gold:
        return 0.0
    # Boundary score: exact boundaries get 1, partial overlap gets overlap/union.
    scores = []
    for p in pred:
        best = 0
        for g in gold:
            inter = overlap(p, g)
            union = max(p[1], g[1]) - min(p[0], g[0])
            if union:
                best = max(best, inter / union)
        scores.append(best)
    return sum(scores) / len(scores)

def evaluate(predictions: dict, gold: dict):
    """Gold/pred format:
    {
      "record_id": [
        {"start": 10, "end": 20, "type": "PERSON"}
      ]
    }
    """
    per_type = {}
    all_p, all_g = [], []
    for typ in PII_TYPES:
        p = [(x["start"], x["end"]) for rid, xs in predictions.items()
             for x in xs if x["type"] == typ]
        g = [(x["start"], x["end"]) for rid, xs in gold.items()
             for x in xs if x["type"] == typ]
        matched = set()
        tp = 0
        for pp in p:
            candidates = [i for i, gg in enumerate(g)
                          if i not in matched and overlap(pp, gg) > 0]
            if candidates:
                i = max(candidates, key=lambda j: overlap(pp, g[j]))
                matched.add(i)
                tp += 1
        fp, fn = len(p)-tp, len(g)-tp
        precision = tp/(tp+fp) if tp+fp else 1.0
        recall = tp/(tp+fn) if tp+fn else 1.0
        f1 = 2*precision*recall/(precision+recall) if precision+recall else 0
        per_type[typ] = {
            "tp": tp, "fp": fp, "fn": fn,
            "precision": precision, "recall": recall, "f1": f1,
        }
        all_p.extend(p); all_g.extend(g)

    macro_precision = sum(v["precision"] for v in per_type.values()) / len(per_type)
    macro_recall = sum(v["recall"] for v in per_type.values()) / len(per_type)
    macro_f1 = sum(v["f1"] for v in per_type.values()) / len(per_type)

    # Custom metric:
    # PPI = PII Protection Index. It rewards (1) catching PII, (2) exact
    # boundaries, and (3) avoiding unnecessary redactions. It is intentionally
    # reported separately from standard F1.
    boundary = span_f1(all_p, all_g)
    specificity = macro_precision
    coverage = macro_recall
    ppi = 100 * (0.55*coverage + 0.30*boundary + 0.15*specificity)

    total_gold = len(all_g)
    missed = max(0, total_gold - sum(v["tp"] for v in per_type.values()))
    leakage_rate = missed/total_gold if total_gold else 0

    return {
        "per_type": per_type,
        "macro_precision": macro_precision,
        "macro_recall": macro_recall,
        "macro_f1": macro_f1,
        "boundary_f1": boundary,
        "pii_protection_index": ppi,
        "leakage_rate": leakage_rate,
    }

def save_report(result, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
