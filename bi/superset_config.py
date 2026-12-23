import os
from urllib.parse import quote_plus

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
password = quote_plus(os.environ["POSTGRES_PASSWORD"])
SQLALCHEMY_DATABASE_URI = f"postgresql+psycopg2://superset:{password}@postgres/superset"
CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_REDIS_URL": "redis://redis:6379/0",
    "CACHE_DEFAULT_TIMEOUT": 60,
    "CACHE_KEY_PREFIX": "fitness_",
}
DATA_CACHE_CONFIG = {**CACHE_CONFIG, "CACHE_KEY_PREFIX": "fitness_data_"}
WTF_CSRF_ENABLED = True
