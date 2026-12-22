from pathlib import Path

RULES_FILE = Path(__file__).with_name("rules.txt")


def load_chunks() -> list[str]:
    """Вернуть каждый абзац учебных правил отдельным фрагментом для поиска."""
    text = RULES_FILE.read_text(encoding="utf-8")
    paragraphs = text.split("\n\n")
    return [paragraph.strip() for paragraph in paragraphs if paragraph.strip()]
