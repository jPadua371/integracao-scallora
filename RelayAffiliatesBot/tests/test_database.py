from app.storage.database import Database


def test_reference_upsert_and_read(tmp_path):
    db = Database(tmp_path / "test.sqlite3")
    db.add_reference("amazon", "asin:b012345678", "https://amazon.com.br/dp/B012345678",
                     "https://amzn.to/abc123")
    result = db.get_reference("amazon", "ASIN:B012345678")
    assert result is not None
    assert result["affiliate_url"] == "https://amzn.to/abc123"
    db.add_reference("amazon", "ASIN:B012345678", "https://amazon.com.br/dp/B012345678",
                     "https://amzn.to/newlink")
    assert db.get_reference("amazon", "ASIN:B012345678")["affiliate_url"] == "https://amzn.to/newlink"


def test_event_exists_reports_only_claimed_events(tmp_path):
    db = Database(tmp_path / "events.sqlite3")
    assert not db.event_exists("source:message:10")
    assert db.claim_event("source:message:10", "source", [10])
    assert db.event_exists("source:message:10")


def test_failed_relay_event_can_be_claimed_again_for_history_retry(tmp_path):
    db = Database(tmp_path / "retry.sqlite3")
    assert db.claim_event("source:message:11", "source", [11])
    db.update_event("source:message:11", "FAILED_RELAY", error="temporary network error")

    assert db.event_status("source:message:11") == "FAILED_RELAY"
    assert db.claim_event("source:message:11", "source", [11])
    assert db.event_status("source:message:11") == "RECEIVED"
    assert not db.claim_event("source:message:11", "source", [11])


def test_conversion_attempts_are_available_for_administrative_log(tmp_path):
    from types import SimpleNamespace

    db = Database(tmp_path / "conversions.sqlite3")
    assert db.claim_event("src:message:1", "-100source", [1])
    db.add_conversion("src:message:1", SimpleNamespace(
        marketplace="shopee", original_url="https://shopee.com.br/product/1/2",
        status="NOT_CONVERTED", affiliate_url=None, reason="Sem referência",
    ))
    rows = db.list_conversion_attempts()
    assert len(rows) == 1
    assert rows[0]["marketplace"] == "shopee"
    assert rows[0]["source_chat"] == "-100source"
    assert rows[0]["reason"] == "Sem referência"


def test_template_last_used_persists_per_category(tmp_path):
    db = Database(tmp_path / "templates.sqlite3")
    assert db.get_last_template_id("cozinha") is None
    db.set_last_template_id("cozinha", "native-cozinha-3")
    assert db.get_last_template_id("cozinha") == "native-cozinha-3"
    assert db.get_last_template_id("quarto") is None
