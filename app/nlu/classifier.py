"""Intent / domain classifier runtime wrapping trained MiniLM multitask weights."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import torch
from transformers import AutoTokenizer

from app.nlu.multitask_model import MultiTaskIntentModel


class IntentClassifier:
    """Loads multitask weights once and predicts domain + top intents."""

    def __init__(self, model_dir: str | Path, device: str = "cpu", max_length: int = 64):
        self.model_dir = Path(model_dir)
        self.device = torch.device(device if device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu"))
        self.max_length = max_length

        with open(self.model_dir / "multitask_config.json", encoding="utf-8") as f:
            config = json.load(f)
        self.max_length = int(config.get("max_length", max_length))

        with open(self.model_dir / "label_maps.json", encoding="utf-8") as f:
            label_maps = json.load(f)
        self.id2domain = {int(k): v for k, v in label_maps["id2domain"].items()}
        self.id2intent = {int(k): v for k, v in label_maps["id2intent"].items()}

        self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir))
        self.model = MultiTaskIntentModel.from_pretrained(str(self.model_dir))
        self.model.to(self.device)
        self.model.eval()

    def predict(self, text: str, top_k_intents: int = 3) -> dict[str, Any]:
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=self.max_length,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        start = time.perf_counter()
        with torch.no_grad():
            outputs = self.model(**inputs)
        latency_ms = (time.perf_counter() - start) * 1000

        domain_probs = torch.softmax(outputs["domain_logits"], dim=-1)[0]
        intent_probs = torch.softmax(outputs["intent_logits"], dim=-1)[0]

        domain_id = int(domain_probs.argmax())
        k = min(top_k_intents, intent_probs.shape[-1])
        top_intent_ids = torch.topk(intent_probs, k=k).indices.tolist()

        intent_id = top_intent_ids[0]
        return {
            "text": text,
            "domain": self.id2domain[domain_id],
            "domain_confidence": round(float(domain_probs[domain_id]), 4),
            "intent": self.id2intent[intent_id],
            "intent_confidence": round(float(intent_probs[intent_id]), 4),
            "top_intents": [
                {
                    "intent": self.id2intent[i],
                    "confidence": round(float(intent_probs[i]), 4),
                }
                for i in top_intent_ids
            ],
            "latency_ms": round(latency_ms, 2),
        }
