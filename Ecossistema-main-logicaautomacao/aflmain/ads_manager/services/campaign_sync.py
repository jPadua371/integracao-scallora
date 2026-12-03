from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from core.data_provenance import record_provenance, create_data_relationship

from ads_manager.models import Campaign
from ads_manager.providers.meta_provider import MetaAdsProvider
from ads_manager.services.encryption import TokenEncryptionError, decrypt_token
from ads_manager.services.meta import MetaAPIError


CAMPAIGN_SYNC_INTERVAL = timedelta(minutes=10)


def synchronize_campaigns(connection, account, *, force=False):
    """Synchronize a selected account once per interval and return its DB rows.

    The dashboard and the dedicated campaigns page intentionally share this
    persisted source of truth. Errors are propagated so callers can continue
    showing the last successful snapshot without corrupting it.
    """
    now = timezone.now()
    last_sync = account.last_campaign_sync_at
    if not force and last_sync and (now - last_sync) < CAMPAIGN_SYNC_INTERVAL:
        return Campaign.objects.filter(ad_account=account)

    try:
        namespace = f"META:{connection.external_user_id}:app:{connection.application_credential_id or 'env'}"
        token = decrypt_token(
            connection.encrypted_access_token,
            user_id=connection.user_id if connection.encrypted_access_token.startswith("utok1::") else None,
            namespace=namespace,
        )
        app_secret = None
        api_version = None
        if connection.application_credential_id:
            app_credentials = connection.application_credential.get_credentials()
            app_secret = app_credentials.get("app_secret")
            api_version = app_credentials.get("api_version")
        provider = MetaAdsProvider(token, app_secret=app_secret, api_version=api_version)
        remote_campaigns = provider.list_campaigns(account.normalized_id)
    except (MetaAPIError, TokenEncryptionError) as exc:
        try:
            from notifications.services import record_integration_failure
            record_integration_failure(
                connection.user,
                "meta_ads",
                "campaign_sync",
                source_reference=f"AdAccount:{account.pk}",
                error=exc,
            )
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Não foi possível registrar falha de sincronização Meta Ads")
        raise
    synchronized_ids = []

    with transaction.atomic():
        record_provenance(
            account,
            user=connection.user,
            source_system="meta_ads_api",
            platform="meta",
            entity_type="ad_account",
            external_id=account.external_id,
            source_reference=f"ads_manager.AdAccount:{account.pk}",
            payload={"name": account.name, "currency": account.currency, "timezone": account.timezone_name},
        )
        for item in remote_campaigns:
            external_id = str(item.get("id") or "").strip()
            if not external_id:
                continue
            synchronized_ids.append(external_id)
            campaign, _ = Campaign.objects.update_or_create(
                ad_account=account,
                external_id=external_id,
                defaults={
                    "name": item.get("name") or "Campanha sem nome",
                    "objective": item.get("objective") or "",
                    "status": item.get("status") or "",
                    "effective_status": item.get("effective_status") or "",
                    "daily_budget": item.get("daily_budget") or "",
                    "lifetime_budget": item.get("lifetime_budget") or "",
                    "external_created_at": parse_datetime(item.get("created_time") or "") if item.get("created_time") else None,
                    "synced_at": now,
                },
            )
            record_provenance(
                campaign,
                user=connection.user,
                source_system="meta_ads_api",
                platform="meta",
                entity_type="ad_campaign",
                external_id=external_id,
                source_reference=f"ads_manager.AdAccount:{account.pk}/campaign:{external_id}",
                import_batch_reference=f"ad-account:{account.external_id}",
                payload={key: item.get(key) for key in ("id", "name", "objective", "status", "effective_status", "daily_budget", "lifetime_budget", "created_time")},
            )
            create_data_relationship(
                account,
                campaign,
                user=connection.user,
                relationship_type="account_campaign",
                match_method="internal_fk",
                evidence_reference=f"ads_manager.Campaign.ad_account_id={account.pk}",
            )

        existing = Campaign.objects.filter(ad_account=account)
        if synchronized_ids:
            existing.exclude(external_id__in=synchronized_ids).delete()
        else:
            existing.delete()
        account.last_campaign_sync_at = now
        account.save(update_fields=["last_campaign_sync_at"])

    try:
        from notifications.services import resolve_integration_failure
        resolve_integration_failure(
            connection.user, "meta_ads", "campaign_sync",
            source_reference=f"AdAccount:{account.pk}",
        )
    except Exception:
        import logging
        logging.getLogger(__name__).exception("Não foi possível resolver alerta de sincronização Meta Ads")
    return Campaign.objects.filter(ad_account=account)
