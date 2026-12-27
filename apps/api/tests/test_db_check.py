from sqlalchemy import create_engine

from app import db_check


def test_unreachable_database_is_reported_without_raising(monkeypatch, capsys):
    # Port 1 refuses connections, so this fails at once and needs no network.
    engine = create_engine(
        "postgresql+psycopg://user:hunter2@127.0.0.1:1/none",
        connect_args={"connect_timeout": 2},
    )
    monkeypatch.setattr(db_check, "engine", engine)

    assert db_check.database_reachable() is False
    err = capsys.readouterr().err
    assert "db_check:" in err
    assert "hunter2" not in err


def test_reachable_database(monkeypatch):
    monkeypatch.setattr(db_check, "engine", create_engine("sqlite://"))

    assert db_check.database_reachable() is True
