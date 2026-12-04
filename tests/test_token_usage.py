"""Tests for the SwiftBar token-usage plugin.

The plugin renders silently broken zeros when ccusage's JSON shape drifts
(empirically: ccusage v19 renamed `date` → `period` and absorbed the
@ccusage/codex CLI, and the plugin showed $0.00 for weeks before anyone
noticed). It also used to show identical per-agent costs on any day both
tools ran, because the *merged* `ccusage daily` collapses such days into one
record with no per-agent split. v3 fixes that by calling the per-agent
subcommands (`ccusage claude daily` / `ccusage codex daily`) and normalizing
their two different schemas. The fixtures in tests/fixtures/ capture the
current per-agent shapes; bump them deliberately when bumping the major in
the plugin's CCUSAGE_PKG.
"""

import importlib.util
import json
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parent.parent
PLUGIN = REPO_DIR / "swiftbar_plugins" / "ai_token_usage.1m.py"
FIXTURES = REPO_DIR / "tests" / "fixtures"


def _load_plugin():
    # The plugin filename contains a SwiftBar refresh-interval token
    # ("1m"), so it can't be imported by name. Load it via importlib.
    spec = importlib.util.spec_from_file_location("ai_token_usage", PLUGIN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def plugin():
    return _load_plugin()


@pytest.fixture
def claude_data():
    return json.loads((FIXTURES / "ccusage_claude_daily.json").read_text())


@pytest.fixture
def codex_data():
    return json.loads((FIXTURES / "ccusage_codex_daily.json").read_text())


# ─── parse_records ──────────────────────────────────────────────────────────

def test_parse_records_unwraps_daily_key(plugin, claude_data):
    records = plugin.parse_records(claude_data, required=("date", "totalCost"))
    assert len(records) == 3
    assert records[0]["date"] == "2026-05-19"


def test_parse_records_accepts_bare_list(plugin, claude_data):
    # Some ccusage versions might emit a top-level list instead of {"daily":...}.
    records = plugin.parse_records(claude_data["daily"], required=("date", "totalCost"))
    assert len(records) == 3


def test_parse_records_validates_per_agent_cost_key(plugin, codex_data):
    # Codex uses costUSD, not totalCost — parse_records must accept the key the
    # caller declares, and reject when it's absent.
    records = plugin.parse_records(codex_data, required=("date", "costUSD"))
    assert len(records) == 2
    with pytest.raises(plugin.CcusageError, match="missing fields"):
        plugin.parse_records(codex_data, required=("date", "totalCost"))


def test_parse_records_raises_on_missing_required_fields(plugin):
    bad = {"daily": [{"day": "2026-05-19", "cost": 1.0}]}  # old/foreign shape
    with pytest.raises(plugin.CcusageError, match="missing fields"):
        plugin.parse_records(bad, required=("date", "totalCost"))


def test_parse_records_raises_on_unexpected_shape(plugin):
    with pytest.raises(plugin.CcusageError, match="unexpected ccusage shape"):
        plugin.parse_records("use npx ccusage instead")  # a deprecation msg


def test_parse_records_accepts_empty_list(plugin):
    """An empty record list is valid — it means 'no usage in the window' —
    and must not be confused with a schema break."""
    assert plugin.parse_records({"daily": []}) == []


# ─── normalize ──────────────────────────────────────────────────────────────

def test_normalize_claude_maps_canonical_keys(plugin, claude_data):
    records = plugin.normalize(claude_data["daily"], "claude")
    r = records[0]
    assert r["period"] == "2026-05-19"          # date → period
    assert r["totalCost"] == pytest.approx(1.23)
    assert r["cacheReadTokens"] == 10000
    assert r["cacheCreationTokens"] == 500


def test_normalize_codex_translates_divergent_schema(plugin, codex_data):
    records = plugin.normalize(codex_data["daily"], "codex")
    r = records[0]
    assert r["period"] == "2026-05-15"
    assert r["totalCost"] == pytest.approx(1.00)         # costUSD → totalCost
    assert r["cacheReadTokens"] == 250000                 # cachedInputTokens → cacheReadTokens
    assert r["cacheCreationTokens"] == 0                  # codex has no cache-creation


# ─── extract_totals ─────────────────────────────────────────────────────────

def test_extract_totals_filters_by_period_prefix(plugin, claude_data, codex_data):
    claude = plugin.normalize(claude_data["daily"], "claude")
    codex = plugin.normalize(codex_data["daily"], "codex")

    today_claude = plugin.extract_totals(claude, period_filter="2026-05-19")
    assert today_claude["cost"] == pytest.approx(1.23)
    assert today_claude["output"] == 2000

    month_claude = plugin.extract_totals(claude, period_filter="2026-05")
    assert month_claude["cost"] == pytest.approx(1.23 + 4.00 + 2.00)

    month_codex = plugin.extract_totals(codex, period_filter="2026-05")
    assert month_codex["cost"] == pytest.approx(1.00 + 0.50)


def test_extract_totals_no_filter_sums_all(plugin, claude_data):
    claude = plugin.normalize(claude_data["daily"], "claude")
    total = plugin.extract_totals(claude)
    assert total["cost"] == pytest.approx(1.23 + 4.00 + 2.00)


def test_mixed_day_splits_per_agent(plugin, claude_data, codex_data):
    """Regression for the bug that motivated v3: on a day both tools ran, the
    old merged-daily approach showed each agent the full combined cost (so the
    two rows were identical). With per-agent subcommands the split is real and
    the combined total is their sum."""
    claude = plugin.normalize(claude_data["daily"], "claude")
    codex = plugin.normalize(codex_data["daily"], "codex")

    claude_15 = plugin.extract_totals(claude, period_filter="2026-05-15")
    codex_15 = plugin.extract_totals(codex, period_filter="2026-05-15")

    assert claude_15["cost"] == pytest.approx(4.00)
    assert codex_15["cost"] == pytest.approx(1.00)
    assert claude_15["cost"] != codex_15["cost"]                 # no longer identical
    assert claude_15["cost"] + codex_15["cost"] == pytest.approx(5.00)


# ─── cache line rendering ───────────────────────────────────────────────────

def test_codex_cache_line_omits_creation(plugin, capsys):
    """Codex reports no cache-creation metric, so its cache line must show only
    reads — never a misleading '/ 0 created'."""
    codex_today = {"cost": 5.81, "output": 20123, "cache_read": 6316800, "cache_create": 0}
    plugin._print_agent_today("🟢", "Codex", codex_today, plugin.COLOR_CODEX,
                              show_cache_create=False)
    out = capsys.readouterr().out
    assert "read" in out
    assert "created" not in out


def test_claude_cache_line_keeps_creation(plugin, capsys):
    claude_today = {"cost": 70.0, "output": 1000, "cache_read": 100000, "cache_create": 5000}
    plugin._print_agent_today("🟠", "Claude Code", claude_today, plugin.COLOR_CLAUDE,
                              show_cache_create=True)
    out = capsys.readouterr().out
    assert "read" in out and "created" in out


# ─── opencode (local SQLite) ────────────────────────────────────────────────

def _make_opencode_db(tmp_path, messages):
    """Create a minimal OpenCode-shaped SQLite database in tmp_path.

    Rows are typed 'assistant' by default; pass a 2-tuple ("row_type", msg)
    in `messages` to write a non-assistant row (e.g. "user").
    """
    import sqlite3
    db = tmp_path / "opencode.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, type TEXT NOT NULL DEFAULT 'assistant', data TEXT NOT NULL)")
    for i, item in enumerate(messages):
        item_type, msg = (item[0], item[1]) if isinstance(item, tuple) else ("assistant", item)
        conn.execute("INSERT INTO session_message (id, type, data) VALUES (?, ?, ?)",
                     (f"msg_{i}", item_type, json.dumps(msg)))
    conn.commit()
    conn.close()
    return str(db)


def _assistant_msg(cost, created_ms, **overrides):
    msg = {
        "time": {"created": created_ms},
        "agent": "build",
        "model": {"id": "test/model", "providerID": "openrouter"},
        "content": [],
        "finish": "stop",
        "cost": cost,
        "tokens": {"input": 100, "output": 50, "cache": {"read": 200, "write": 0}},
    }
    msg.update(overrides)
    return msg


def test_fetch_opencode_sums_priced_turns(plugin, tmp_path):
    db = _make_opencode_db(tmp_path, [
        _assistant_msg(0.01, 1796349366115),
        _assistant_msg(0.02, 1796349368289),
    ])
    records = plugin.fetch_opencode(db)
    assert len(records) == 2
    assert sum(r["totalCost"] for r in records) == pytest.approx(0.03)
    assert records[0]["period"] == records[1]["period"]  # same local day


def test_fetch_opencode_skips_error_and_unfinished_turns(plugin, tmp_path):
    db = _make_opencode_db(tmp_path, [
        _assistant_msg(None, 1796349912746, finish="error",
                        error={"type": "provider.quota", "message": "402"}),
        {"time": {"created": 1796350198116}, "agent": "build",
         "model": {"id": "test/model", "providerID": "openrouter"},
         "content": [], "finish": "stop"},                    # in-flight: no cost
        _assistant_msg(0.05, 1796349366115),
    ])
    records = plugin.fetch_opencode(db)
    assert len(records) == 1
    assert records[0]["totalCost"] == pytest.approx(0.05)


def test_fetch_opencode_skips_zero_and_negative_costs(plugin, tmp_path):
    db = _make_opencode_db(tmp_path, [
        _assistant_msg(0, 1796349366115),
        _assistant_msg(-1, 1796349366115),
        _assistant_msg(0.1, 1796349366115),
    ])
    records = plugin.fetch_opencode(db)
    assert [r["totalCost"] for r in records] == [pytest.approx(0.1)]


def test_fetch_opencode_missing_db_raises(plugin, tmp_path):
    with pytest.raises(plugin.OpenCodeError, match="not found"):
        plugin.fetch_opencode(str(tmp_path / "nonexistent.db"))


def test_fetch_opencode_rejects_non_sqlite_file(plugin, tmp_path):
    bad = tmp_path / "not_a_db.db"
    bad.write_text("this is not a sqlite database at all")
    with pytest.raises(plugin.OpenCodeError, match="could not read"):
        plugin.fetch_opencode(str(bad))


def test_fetch_opencode_rejects_wrong_schema(plugin, tmp_path):
    """A valid SQLite file whose session_message table has the wrong shape
    must raise, not silently render $0.00 — the same failure mode the ccusage
    schema check exists for."""
    import sqlite3
    db = tmp_path / "wrong.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE session_message (id TEXT)")  # missing data column
    conn.commit(); conn.close()
    with pytest.raises(plugin.OpenCodeError, match="could not read"):
        plugin.fetch_opencode(str(db))


def test_fetch_opencode_skips_unparseable_rows(plugin, tmp_path):
    import sqlite3
    db = tmp_path / "mix.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE session_message (id TEXT PRIMARY KEY, type TEXT NOT NULL DEFAULT 'assistant', data TEXT NOT NULL)")
    conn.execute("INSERT INTO session_message (id, data) VALUES ('a', ?)",
                 (json.dumps(_assistant_msg(0.01, 1796349366115)),))
    conn.execute("INSERT INTO session_message (id, data) VALUES ('b', 'not json at all')")
    conn.execute("INSERT INTO session_message (id, data) VALUES ('c', '[1,2,3]')")
    conn.commit(); conn.close()
    records = plugin.fetch_opencode(str(db))
    assert len(records) == 1
    assert records[0]["totalCost"] == pytest.approx(0.01)


def test_fetch_opencode_local_timezone_bucketing(plugin, tmp_path):
    """The local-date bucket must match datetime.now()'s calendar day, not UTC."""
    import datetime as dt
    now_ms = int(dt.datetime.now().timestamp() * 1000)
    db = _make_opencode_db(tmp_path, [_assistant_msg(0.01, now_ms)])
    records = plugin.fetch_opencode(db)
    today = dt.datetime.now().strftime("%Y-%m-%d")
    assert records[0]["period"] == today


def test_opencode_extract_totals_sums_and_filters(plugin, tmp_path):
    db = _make_opencode_db(tmp_path, [
        _assistant_msg(0.01, 1796349366115),   # today-ish
        _assistant_msg(0.02, 1796350000000),   # also today-ish
    ])
    records = plugin.fetch_opencode(db)
    total = plugin.extract_totals(records)
    assert total["cost"] == pytest.approx(0.03)
    assert total["output"] == 100
    assert total["cache_read"] == 400
