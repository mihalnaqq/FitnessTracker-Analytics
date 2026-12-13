"""Создать локальные пароли при первом запуске. Существующий .env не меняется."""
from pathlib import Path
from secrets import token_hex

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if env.exists():
    print(".env уже существует, настройки сохранены")
else:
    template = (root / ".env.example").read_text(encoding="utf-8").splitlines()
    with env.open("x", encoding="utf-8") as file:
        for line in template:
            file.write(line + (token_hex(32) if line.endswith("=") else "") + "\n")
    print("Локальные настройки записаны в .env")
