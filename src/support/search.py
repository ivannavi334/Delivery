import os

import httpx

from .embeddings import embed
from .knowledge import load_chunks

QDRANT_URL = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
COLLECTION = f"{QDRANT_URL}/collections/delivery_rules"


def index_rules() -> int:
    """Записать абзацы в Qdrant и убрать лишние записи при сокращении файла."""
    chunks = load_chunks()
    if not chunks:
        raise ValueError("Файл правил пуст")

    points = [
        {
            "id": number,
            "vector": embed(text, "passage"),
            "payload": {"text": text, "number": number},
        }
        for number, text in enumerate(chunks, start=1)
    ]
    with httpx.Client(timeout=15) as client:
        info = client.get(COLLECTION)
        if info.status_code == 404:
            config = {"vectors": {"size": 384, "distance": "Cosine"}}
            client.put(COLLECTION, json=config).raise_for_status()
        else:
            info.raise_for_status()

        client.put(
            f"{COLLECTION}/points?wait=true", json={"points": points}
        ).raise_for_status()
        extra = {"key": "number", "range": {"gt": len(points)}}
        client.post(
            f"{COLLECTION}/points/delete?wait=true", json={"filter": {"must": [extra]}}
        ).raise_for_status()
    return len(points)


def search_rules(question: str, limit: int = 2) -> list[tuple[str, float]]:
    """Вернуть ближайшие правила и их косинусное сходство с вопросом."""
    query = {"query": embed(question, "query"), "limit": limit, "with_payload": True}
    response = httpx.post(f"{COLLECTION}/points/query", json=query, timeout=10)
    response.raise_for_status()
    points = response.json()["result"]["points"]
    return [(point["payload"]["text"], point["score"]) for point in points]


if __name__ == "__main__":
    print(f"Загружено правил: {index_rules()}")
