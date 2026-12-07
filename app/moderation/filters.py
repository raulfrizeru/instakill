"""Spam filters and their shared, validated verdict schema."""

from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class SpamVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_spam: bool
    category: Literal["none", "scam", "promotion", "engagement_bait"]
    reason: str = Field(max_length=300)


class SpamFilter(Protocol):
    def check(self, text: str) -> SpamVerdict: ...


class ClassifierSpamFilter:
    MODEL = "mshenoda/roberta-spam"
    REVISION = "d0544d2a88175d3f3d3f73acff55d2adf0b9bd58"

    def __init__(self, classifier=None) -> None:
        self._classifier = classifier

    def _load_classifier(self):
        if self._classifier is None:
            from transformers import pipeline

            self._classifier = pipeline(
                "text-classification",
                model=self.MODEL,
                revision=self.REVISION,
                device=-1,
                framework="pt",
            )
        return self._classifier

    def check(self, text: str) -> SpamVerdict:
        outputs = self._load_classifier()(
            text, top_k=None, truncation=True, max_length=512
        )
        if isinstance(outputs, dict):
            outputs = [outputs]
        probabilities = {
            item["label"]: float(item["score"])
            for item in outputs
            if "label" in item and "score" in item
        }
        if "LABEL_1" not in probabilities:
            raise ValueError("classifier response did not contain LABEL_1")
        spam_probability = probabilities["LABEL_1"]
        is_spam = spam_probability >= 0.5
        return SpamVerdict(
            is_spam=is_spam,
            category="promotion" if is_spam else "none",
            reason=(
                f"Classifier marked this as {'spam' if is_spam else 'not spam'} "
                f"(spam probability {spam_probability:.3f})."
            ),
        )
