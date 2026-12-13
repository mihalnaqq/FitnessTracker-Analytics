import json
from datetime import UTC, datetime

from .model import SLOT, boundary, catalog, reading

for user, device in catalog(5, 42):
    print(json.dumps(reading(user, device, boundary(datetime.now(UTC)) - SLOT)))
