import pytest
from sqlalchemy.engine import make_url

from app.config import Settings


@pytest.mark.parametrize("scheme", ["postgresql", "postgres", "postgresql+psycopg"])
@pytest.mark.parametrize("host", ["aws-0-example.pooler.supabase.com", "db.example.supabase.co"])
def test_postgres_url_uses_psycopg_and_supabase_ssl(scheme: str, host: str) -> None:
    config = Settings(database_url=f"{scheme}://user:p%40ss%25word@{host}:5432/postgres")
    url = make_url(config.sqlalchemy_database_url)
    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss%word"
    assert url.query["sslmode"] == "require"


def test_preserve_explicit_ssl_and_query_parameters() -> None:
    config = Settings(database_url="postgresql://user:pass@db.example.supabase.co/postgres?sslmode=verify-full&connect_timeout=5")
    assert make_url(config.sqlalchemy_database_url).query == {"sslmode": "verify-full", "connect_timeout": "5"}


@pytest.mark.parametrize("url", [
    "sqlite+pysqlite:///:memory:",
    "postgresql+psycopg://user:pass@localhost/postgres",
    "postgresql+psycopg://user:pass@supabase.com.example.org/postgres",
])
def test_unrelated_database_urls_do_not_receive_supabase_ssl(url: str) -> None:
    assert Settings(database_url=url).sqlalchemy_database_url == url
