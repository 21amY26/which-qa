"""Evaluate the trained MiniLM multitask intent/domain classifier on real labeled data.

Loads the trained weights from `model_results/minilm_multitask_results/minilm_multitask/`
and runs them over the real, human/LLM-labeled eval set
`data/generated/intents_eval.jsonl` (2,880 examples). No synthetic substitute is used
here — these numbers reflect the actual trained model against real labels.

Outputs:
  eval_results/intent_classifier_metrics.json   — all computed numbers
  eval_results/intent_classifier_report.md      — human-readable summary tables
  eval_results/intent_confusion_matrix_domain.png
  eval_results/intent_per_intent_f1.png

Usage:
  python scripts/evaluate_intent_classifier.py
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from app.config import get_settings  # noqa: E402
from app.nlu.classifier import IntentClassifier  # noqa: E402

EVAL_SET_PATH = REPO_ROOT / "data" / "generated" / "intents_eval.jsonl"
OUTPUT_DIR = REPO_ROOT / "eval_results"


def load_eval_set(path: Path) -> list[dict]:
    examples = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                examples.append(json.loads(line))
    return examples


def run_predictions(classifier: IntentClassifier, examples: list[dict]) -> list[dict]:
    results = []
    n = len(examples)
    for i, ex in enumerate(examples):
        pred = classifier.predict(ex["text"])
        results.append(
            {
                "text": ex["text"],
                "true_domain": ex["domain"],
                "true_intent": ex["intent"],
                "pred_domain": pred["domain"],
                "pred_intent": pred["intent"],
                "domain_confidence": pred["domain_confidence"],
                "intent_confidence": pred["intent_confidence"],
                "latency_ms": pred["latency_ms"],
            }
        )
        if (i + 1) % 500 == 0 or (i + 1) == n:
            print(f"  predicted {i + 1}/{n}")
    return results


def macro_weighted_f1(y_true: list[str], y_pred: list[str], labels: list[str]) -> dict:
    """Per-class precision/recall/F1 + macro & weighted averages (no sklearn dependency issues)."""
    per_class = {}
    support = Counter(y_true)
    for label in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == label and p == label)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != label and p == label)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == label and p != label)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if (precision + recall) > 0
            else 0.0
        )
        per_class[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": support.get(label, 0),
        }
    total = sum(support.values())
    macro_f1 = float(np.mean([v["f1"] for v in per_class.values()])) if per_class else 0.0
    macro_precision = float(np.mean([v["precision"] for v in per_class.values()])) if per_class else 0.0
    macro_recall = float(np.mean([v["recall"] for v in per_class.values()])) if per_class else 0.0
    weighted_f1 = (
        sum(v["f1"] * v["support"] for v in per_class.values()) / total if total else 0.0
    )
    weighted_precision = (
        sum(v["precision"] * v["support"] for v in per_class.values()) / total if total else 0.0
    )
    weighted_recall = (
        sum(v["recall"] * v["support"] for v in per_class.values()) / total if total else 0.0
    )
    return {
        "per_class": per_class,
        "macro_f1": round(macro_f1, 4),
        "macro_precision": round(macro_precision, 4),
        "macro_recall": round(macro_recall, 4),
        "weighted_f1": round(weighted_f1, 4),
        "weighted_precision": round(weighted_precision, 4),
        "weighted_recall": round(weighted_recall, 4),
    }


def confusion_matrix(y_true: list[str], y_pred: list[str], labels: list[str]) -> np.ndarray:
    idx = {label: i for i, label in enumerate(labels)}
    mat = np.zeros((len(labels), len(labels)), dtype=int)
    for t, p in zip(y_true, y_pred):
        mat[idx[t], idx[p]] += 1
    return mat


def top_confused_pairs(cm: np.ndarray, labels: list[str], top_n: int = 20) -> list[dict]:
    pairs = []
    for i in range(len(labels)):
        for j in range(len(labels)):
            if i != j and cm[i, j] > 0:
                pairs.append(
                    {
                        "true": labels[i],
                        "pred": labels[j],
                        "count": int(cm[i, j]),
                    }
                )
    pairs.sort(key=lambda x: -x["count"])
    return pairs[:top_n]


def confidence_calibration(
    results: list[dict], confidence_key: str, correct_key_true: str, correct_key_pred: str, n_bins: int = 10
) -> list[dict]:
    bins = [[] for _ in range(n_bins)]
    for r in results:
        conf = r[confidence_key]
        correct = r[correct_key_true] == r[correct_key_pred]
        bin_idx = min(int(conf * n_bins), n_bins - 1)
        bins[bin_idx].append(correct)
    out = []
    for i, bucket in enumerate(bins):
        lo, hi = i / n_bins, (i + 1) / n_bins
        if bucket:
            acc = sum(bucket) / len(bucket)
        else:
            acc = None
        out.append(
            {
                "bin_range": f"[{lo:.1f}, {hi:.1f})",
                "count": len(bucket),
                "accuracy": round(acc, 4) if acc is not None else None,
            }
        )
    return out


def latency_stats(results: list[dict]) -> dict:
    latencies = sorted(r["latency_ms"] for r in results)
    n = len(latencies)
    if n == 0:
        return {}
    mean = sum(latencies) / n
    p50 = latencies[int(0.50 * (n - 1))]
    p95 = latencies[int(0.95 * (n - 1))]
    p99 = latencies[int(0.99 * (n - 1))]
    total_s = sum(latencies) / 1000.0
    throughput = n / total_s if total_s > 0 else 0.0
    return {
        "mean_ms": round(mean, 3),
        "p50_ms": round(p50, 3),
        "p95_ms": round(p95, 3),
        "p99_ms": round(p99, 3),
        "min_ms": round(latencies[0], 3),
        "max_ms": round(latencies[-1], 3),
        "throughput_per_sec": round(throughput, 2),
        "n_samples": n,
    }


def plot_confusion_matrix(cm: np.ndarray, labels: list[str], title: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 0.9), max(5, len(labels) * 0.8)))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    ax.set_title(title)
    for i in range(len(labels)):
        for j in range(len(labels)):
            val = cm[i, j]
            if val > 0:
                ax.text(
                    j, i, str(val), ha="center", va="center",
                    color="white" if val > cm.max() / 2 else "black", fontsize=7,
                )
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_per_intent_f1(per_class: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    items = sorted(per_class.items(), key=lambda kv: kv[1]["f1"])
    labels = [k for k, _ in items]
    f1s = [v["f1"] for _, v in items]
    colors = ["#d62728" if f < 0.6 else "#ff7f0e" if f < 0.85 else "#2ca02c" for f in f1s]

    fig, ax = plt.subplots(figsize=(9, max(6, len(labels) * 0.28)))
    ax.barh(labels, f1s, color=colors)
    ax.set_xlabel("F1 score")
    ax.set_title("Per-intent F1 (sorted ascending)")
    ax.set_xlim(0, 1.0)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def build_markdown_report(metrics: dict) -> str:
    lines = []
    lines.append("# Intent / Domain Classifier — Evaluation Report")
    lines.append("")
    lines.append(
        "Computed on **real trained weights** "
        "(`model_results/minilm_multitask_results/minilm_multitask/`) against the **real "
        f"labeled eval set** (`data/generated/intents_eval.jsonl`, "
        f"{metrics['dataset']['n_examples']} examples). No synthetic data involved — these "
        "numbers are trustworthy as-is."
    )
    lines.append("")
    lines.append("## Overall")
    lines.append("")
    lines.append("| Metric | Domain | Intent |")
    lines.append("|---|---|---|")
    lines.append(
        f"| Accuracy | {metrics['domain']['accuracy']:.4f} | {metrics['intent']['accuracy']:.4f} |"
    )
    lines.append(
        f"| Macro F1 | {metrics['domain']['macro_f1']:.4f} | {metrics['intent']['macro_f1']:.4f} |"
    )
    lines.append(
        f"| Weighted F1 | {metrics['domain']['weighted_f1']:.4f} | {metrics['intent']['weighted_f1']:.4f} |"
    )
    lines.append(
        f"| Macro precision | {metrics['domain']['macro_precision']:.4f} | {metrics['intent']['macro_precision']:.4f} |"
    )
    lines.append(
        f"| Macro recall | {metrics['domain']['macro_recall']:.4f} | {metrics['intent']['macro_recall']:.4f} |"
    )
    lines.append("")

    lines.append("## Latency & Throughput (single-sample CPU inference)")
    lines.append("")
    lat = metrics["latency"]
    lines.append("| Stat | Value |")
    lines.append("|---|---|")
    for k in ["mean_ms", "p50_ms", "p95_ms", "p99_ms", "min_ms", "max_ms", "throughput_per_sec"]:
        lines.append(f"| {k} | {lat[k]} |")
    lines.append("")

    lines.append("## Per-domain accuracy / F1")
    lines.append("")
    lines.append("| Domain | Support | Precision | Recall | F1 |")
    lines.append("|---|---|---|---|---|")
    for label, v in sorted(metrics["domain"]["per_class"].items()):
        lines.append(f"| {label} | {v['support']} | {v['precision']:.4f} | {v['recall']:.4f} | {v['f1']:.4f} |")
    lines.append("")

    lines.append("## Per-intent accuracy / F1")
    lines.append("")
    lines.append("| Intent | Support | Precision | Recall | F1 |")
    lines.append("|---|---|---|---|---|")
    for label, v in sorted(metrics["intent"]["per_class"].items(), key=lambda kv: -kv[1]["support"]):
        lines.append(f"| {label} | {v['support']} | {v['precision']:.4f} | {v['recall']:.4f} | {v['f1']:.4f} |")
    lines.append("")

    lines.append("## Top confused intent pairs (true → predicted)")
    lines.append("")
    lines.append("| True | Predicted | Count |")
    lines.append("|---|---|---|")
    for p in metrics["intent"]["top_confused_pairs"]:
        lines.append(f"| {p['true']} | {p['pred']} | {p['count']} |")
    if not metrics["intent"]["top_confused_pairs"]:
        lines.append("| _(no confusions — perfect predictions on this eval set)_ | | |")
    lines.append("")

    lines.append("## Confidence calibration (intent head)")
    lines.append("")
    lines.append(
        "Mean accuracy of predictions whose top-intent confidence falls in each bucket. "
        "Well-calibrated confidence should track roughly with the bin range."
    )
    lines.append("")
    lines.append("| Confidence bin | Count | Accuracy |")
    lines.append("|---|---|---|")
    for b in metrics["calibration_intent"]:
        acc_str = f"{b['accuracy']:.4f}" if b["accuracy"] is not None else "n/a (0 samples)"
        lines.append(f"| {b['bin_range']} | {b['count']} | {acc_str} |")
    lines.append("")

    lines.append("## Plots")
    lines.append("")
    lines.append("- `eval_results/intent_confusion_matrix_domain.png` — 6x6 domain confusion matrix heatmap")
    lines.append("- `eval_results/intent_per_intent_f1.png` — per-intent F1 bar chart (all 48 intents)")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    settings = get_settings()

    print(f"Loading classifier from {settings.intent_model_dir} ...")
    classifier = IntentClassifier(settings.intent_model_dir, device=settings.device)

    print(f"Loading eval set from {EVAL_SET_PATH} ...")
    examples = load_eval_set(EVAL_SET_PATH)
    print(f"Loaded {len(examples)} examples")

    print("Running predictions (this measures real per-sample CPU latency) ...")
    start = time.perf_counter()
    results = run_predictions(classifier, examples)
    total_wall_s = time.perf_counter() - start
    print(f"Done in {total_wall_s:.1f}s")

    domain_labels = sorted({r["true_domain"] for r in results} | {r["pred_domain"] for r in results})
    intent_labels = sorted({r["true_intent"] for r in results} | {r["pred_intent"] for r in results})

    y_true_domain = [r["true_domain"] for r in results]
    y_pred_domain = [r["pred_domain"] for r in results]
    y_true_intent = [r["true_intent"] for r in results]
    y_pred_intent = [r["pred_intent"] for r in results]

    domain_metrics = macro_weighted_f1(y_true_domain, y_pred_domain, domain_labels)
    domain_metrics["accuracy"] = round(
        sum(1 for t, p in zip(y_true_domain, y_pred_domain) if t == p) / len(results), 4
    )
    intent_metrics = macro_weighted_f1(y_true_intent, y_pred_intent, intent_labels)
    intent_metrics["accuracy"] = round(
        sum(1 for t, p in zip(y_true_intent, y_pred_intent) if t == p) / len(results), 4
    )

    domain_cm = confusion_matrix(y_true_domain, y_pred_domain, domain_labels)
    intent_cm = confusion_matrix(y_true_intent, y_pred_intent, intent_labels)
    intent_metrics["top_confused_pairs"] = top_confused_pairs(intent_cm, intent_labels, top_n=20)

    calibration_domain = confidence_calibration(results, "domain_confidence", "true_domain", "pred_domain")
    calibration_intent = confidence_calibration(results, "intent_confidence", "true_intent", "pred_intent")

    lat = latency_stats(results)
    lat["total_wall_seconds"] = round(total_wall_s, 2)

    metrics = {
        "dataset": {
            "path": str(EVAL_SET_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
            "n_examples": len(results),
        },
        "model_dir": str(settings.intent_model_dir.relative_to(REPO_ROOT)).replace("\\", "/"),
        "domain": domain_metrics,
        "intent": intent_metrics,
        "domain_labels": domain_labels,
        "intent_labels": intent_labels,
        "domain_confusion_matrix": domain_cm.tolist(),
        "latency": lat,
        "calibration_domain": calibration_domain,
        "calibration_intent": calibration_intent,
    }

    metrics_path = OUTPUT_DIR / "intent_classifier_metrics.json"
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"Wrote {metrics_path}")

    plot_confusion_matrix(
        domain_cm, domain_labels, "Domain confusion matrix (6x6)",
        OUTPUT_DIR / "intent_confusion_matrix_domain.png",
    )
    print(f"Wrote {OUTPUT_DIR / 'intent_confusion_matrix_domain.png'}")

    plot_per_intent_f1(intent_metrics["per_class"], OUTPUT_DIR / "intent_per_intent_f1.png")
    print(f"Wrote {OUTPUT_DIR / 'intent_per_intent_f1.png'}")

    report_md = build_markdown_report(metrics)
    report_path = OUTPUT_DIR / "intent_classifier_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    print(f"Wrote {report_path}")

    print("\n=== Summary ===")
    print(f"Domain accuracy: {domain_metrics['accuracy']:.4f}  macro F1: {domain_metrics['macro_f1']:.4f}")
    print(f"Intent accuracy: {intent_metrics['accuracy']:.4f}  macro F1: {intent_metrics['macro_f1']:.4f}")
    print(f"Latency mean/p50/p95: {lat['mean_ms']}/{lat['p50_ms']}/{lat['p95_ms']} ms")
    print(f"Throughput: {lat['throughput_per_sec']} samples/sec")


if __name__ == "__main__":
    main()
