"""SQLite 存储与批量写入测试 (每个测试使用独立临时数据目录)."""
from __future__ import annotations

import sqlite3
import threading

import pytest

from app import db


@pytest.fixture()
def fresh_db(tmp_path):
    db.close_db()
    db.set_data_dir(str(tmp_path))
    db.get_db()
    yield
    db.close_db()
    db.set_data_dir(None)


def make_record(
    usg_id: str,
    *,
    model: str = "gpt-5",
    input_tokens: int = 10,
    output_tokens: int = 5,
    reasoning_tokens: int = 2,
    cache_read_tokens: int = 3,
    cache_write_5m_tokens: int = 1,
    cache_write_1h_tokens: int = 0,
    cost_raw: int = 123456,
    session_id: str = "s1",
) -> dict:
    return {
        "usg_id": usg_id,
        "created_at": "2025-08-16T10:00:00.000Z",
        "model": model,
        "provider": "opencode",
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "reasoning_tokens": reasoning_tokens,
        "cache_read_tokens": cache_read_tokens,
        "cache_write_5m_tokens": cache_write_5m_tokens,
        "cache_write_1h_tokens": cache_write_1h_tokens,
        "cost_raw": cost_raw,
        "cost_usd": cost_raw / 100_000_000.0,
        "key_id": "k1",
        "session_id": session_id,
        "plan": "pro",
    }


def test_insert_batch_counts_new_records_and_updates_existing(fresh_db) -> None:
    assert db.insert_usage_records([make_record("usg_1"), make_record("usg_2")]) == 2
    assert db.insert_usage_records([make_record("usg_1"), make_record("usg_2")]) == 0

    updated = make_record("usg_1", input_tokens=999)
    assert db.insert_usage_records([updated, make_record("usg_3")]) == 1

    row = db.get_db().execute(
        "SELECT input_tokens FROM usage_records WHERE usg_id = 'usg_1'"
    ).fetchone()
    assert row["input_tokens"] == 999
    total = db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()
    assert total["c"] == 3


def test_insert_batch_duplicate_ids_counted_once(fresh_db) -> None:
    assert db.insert_usage_records([make_record("usg_4"), make_record("usg_4")]) == 1
    # 已存在后再重复提交, 不产生新增
    assert db.insert_usage_records([make_record("usg_4"), make_record("usg_4")]) == 0


def test_failed_batch_rolls_back_and_connection_remains_usable(fresh_db) -> None:
    invalid = make_record("usg_invalid")
    del invalid["model"]
    with pytest.raises(KeyError):
        db.insert_usage_records([make_record("usg_before_failure"), invalid])

    assert db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()["c"] == 0
    assert db.insert_usage_records([make_record("usg_after_failure")]) == 1


def test_schema_creates_expected_indexes(fresh_db) -> None:
    rows = db.get_db().execute(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'usage_records'"
    ).fetchall()
    names = {row["name"] for row in rows}
    assert {
        "idx_usage_time",
        "idx_usage_model_time",
        "idx_usage_session_time",
        "idx_usage_cost",
    } <= names


def test_each_connection_has_wal_and_busy_timeout(fresh_db) -> None:
    main_conn = db.get_db()
    assert main_conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert main_conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000

    holder: list[sqlite3.Connection] = []
    thread = threading.Thread(target=lambda: holder.append(db.get_db()))
    thread.start()
    thread.join()
    assert holder[0].execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert holder[0].execute("PRAGMA busy_timeout").fetchone()[0] == 5000


def test_usage_records_page_supports_model_filter_and_sort(fresh_db) -> None:
    db.insert_usage_records(
        [
            make_record("usg_a", model="alpha", cost_raw=100),
            make_record("usg_b", model="beta", cost_raw=200),
        ]
    )
    records, total = db.usage_records_page(model="alpha", sort_by="cost_usd", sort_dir="asc")
    assert total == 1
    assert records[0]["model"] == "alpha"


def test_privacy_salt_is_persistent_and_aliases_are_stable(fresh_db) -> None:
    alias_a = db.anonymize_session_id("session-1")
    alias_b = db.anonymize_session_id("session-2")
    assert alias_a == db.anonymize_session_id("session-1")
    assert alias_a != alias_b
    assert len(alias_a) == 8  # HMAC 前 8 位 hex

    # 关闭连接后重新打开, salt 仍在, 别名不漂移
    db.close_db()
    db.get_db()
    assert db.anonymize_session_id("session-1") == alias_a


def test_close_db_closes_connections_owned_by_worker_threads(fresh_db) -> None:
    holder: list[sqlite3.Connection] = []

    thread = threading.Thread(target=lambda: holder.append(db.get_db()))
    thread.start()
    thread.join()
    db.close_db()

    with pytest.raises(sqlite3.ProgrammingError):
        holder[0].execute("SELECT 1")


def test_close_thread_db_unregisters_current_connection(fresh_db) -> None:
    conn = db.get_db()
    connection_id = id(conn)
    assert connection_id in db._DB_CONNECTIONS
    db.close_thread_db()
    assert connection_id not in db._DB_CONNECTIONS
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_save_settings_accepts_window_days_none(fresh_db) -> None:
    db.save_settings({"window_days": None})
    assert db.get_settings()["window_days"] is None
    db.save_settings({"window_days": 90})
    assert db.get_settings()["window_days"] == 90
