"""Multi-task MiniLM intent model (domain + intent heads)."""

from __future__ import annotations

import json
import os
from typing import Any

import torch
import torch.nn as nn
from transformers import AutoModel


class MultiTaskIntentModel(nn.Module):
    """Shared MiniLM encoder with two linear classification heads."""

    def __init__(
        self,
        base_model_name: str,
        num_domains: int,
        num_intents: int,
        dropout: float = 0.1,
        domain_loss_weight: float = 0.3,
        intent_loss_weight: float = 0.7,
    ):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(base_model_name)
        hidden_size = self.encoder.config.hidden_size

        self.dropout = nn.Dropout(dropout)
        self.domain_head = nn.Linear(hidden_size, num_domains)
        self.intent_head = nn.Linear(hidden_size, num_intents)

        self.domain_loss_weight = domain_loss_weight
        self.intent_loss_weight = intent_loss_weight
        self.num_domains = num_domains
        self.num_intents = num_intents

    @staticmethod
    def mean_pooling(last_hidden_state, attention_mask):
        mask = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
        summed = torch.sum(last_hidden_state * mask, dim=1)
        counts = torch.clamp(mask.sum(dim=1), min=1e-9)
        return summed / counts

    def forward(
        self,
        input_ids=None,
        attention_mask=None,
        token_type_ids=None,
        domain_labels=None,
        intent_labels=None,
        **kwargs,
    ):
        encoder_inputs = {"input_ids": input_ids, "attention_mask": attention_mask}
        if token_type_ids is not None:
            encoder_inputs["token_type_ids"] = token_type_ids

        outputs = self.encoder(**encoder_inputs)
        pooled = self.mean_pooling(outputs.last_hidden_state, attention_mask)
        pooled = self.dropout(pooled)

        domain_logits = self.domain_head(pooled)
        intent_logits = self.intent_head(pooled)

        loss = None
        if domain_labels is not None and intent_labels is not None:
            loss_fct = nn.CrossEntropyLoss()
            domain_loss = loss_fct(domain_logits, domain_labels)
            intent_loss = loss_fct(intent_logits, intent_labels)
            loss = (
                self.domain_loss_weight * domain_loss
                + self.intent_loss_weight * intent_loss
            )

        return {
            "loss": loss,
            "domain_logits": domain_logits,
            "intent_logits": intent_logits,
        }

    @classmethod
    def from_pretrained(cls, save_dir: str) -> "MultiTaskIntentModel":
        with open(os.path.join(save_dir, "multitask_config.json"), encoding="utf-8") as f:
            config: dict[str, Any] = json.load(f)
        model = cls(
            base_model_name=os.path.join(save_dir, "encoder"),
            num_domains=config["num_domains"],
            num_intents=config["num_intents"],
            dropout=config["dropout"],
            domain_loss_weight=config["domain_loss_weight"],
            intent_loss_weight=config["intent_loss_weight"],
        )
        try:
            heads_state = torch.load(
                os.path.join(save_dir, "heads.pt"),
                map_location="cpu",
                weights_only=True,
            )
        except TypeError:
            heads_state = torch.load(
                os.path.join(save_dir, "heads.pt"),
                map_location="cpu",
            )
        model.domain_head.load_state_dict(heads_state["domain_head"])
        model.intent_head.load_state_dict(heads_state["intent_head"])
        return model
