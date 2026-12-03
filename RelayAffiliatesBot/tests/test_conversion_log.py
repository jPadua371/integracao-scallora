from app.core.models import ConversionResult
from app.storage.database import Database
from types import SimpleNamespace


def test_conversion_outcome_is_saved_for_local_notice_log_not_chat(tmp_path):
    db = Database(tmp_path / "conversion-log.sqlite3")
    assert db.claim_event("source:message:9", "-100source", [9])
    db.add_conversion("source:message:9", ConversionResult(
        original_url="https://amazon.com.br/dp/B012345678",
        marketplace="amazon", success=True,
        affiliate_url="https://amazon.com.br/dp/B012345678?tag=loja-20",
        status="TAG_APPLIED", reason="Tag aplicada; confirme a atribuição no portal.",
    ))
    record = db.list_conversion_attempts()[0]
    assert record["status"] == "TAG_APPLIED"
    assert "confirme a atribuição" in record["reason"]
    assert record["source_chat"] == "-100source"


def test_conversion_status_labels_distinguish_manual_and_tag_validation():
    from app.admin.conversion_log import conversion_status_display

    assert conversion_status_display("CONVERTED") == ("CONVERTIDO", "success")
    assert conversion_status_display("REFERENCE_MATCH") == ("CONVERTIDO — REFERÊNCIA", "success")
    assert conversion_status_display("TAG_APPLIED") == ("TAG APLICADA — VALIDAR", "pending")
    assert conversion_status_display("API_ERROR") == ("NÃO CONVERTIDO", "failed")
    assert conversion_status_display("CONVERSION_DISABLED") == ("NÃO TENTADO", "pending")
