from functools import cache
from typing import Literal

import numpy as np
from huggingface_hub import hf_hub_download
from onnxruntime import InferenceSession  # type: ignore[import-untyped]
from tokenizers import Tokenizer

MODEL = "Xenova/multilingual-e5-small"
REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"


@cache
def load_model() -> tuple[Tokenizer, InferenceSession]:
    """Загрузить токенизатор и модель один раз на процесс."""
    tokenizer_path = hf_hub_download(MODEL, "tokenizer.json", revision=REVISION)
    model_path = hf_hub_download(MODEL, "onnx/model_quantized.onnx", revision=REVISION)
    tokenizer = Tokenizer.from_file(tokenizer_path)
    tokenizer.enable_truncation(max_length=512)
    return tokenizer, InferenceSession(model_path, providers=["CPUExecutionProvider"])


def embed(text: str, kind: Literal["query", "passage"]) -> list[float]:
    """Получить нормализованный вектор вопроса или фрагмента правил."""
    tokenizer, model = load_model()
    tokens = tokenizer.encode(f"{kind}: {text}")
    inputs = {
        "input_ids": np.array([tokens.ids], dtype=np.int64),
        "token_type_ids": np.array([tokens.type_ids], dtype=np.int64),
        "attention_mask": np.array([tokens.attention_mask], dtype=np.int64),
    }
    token_vectors = model.run(None, inputs)[0][0]
    vector = token_vectors.mean(axis=0)
    return (vector / np.linalg.norm(vector)).tolist()
