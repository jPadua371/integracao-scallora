"""Avisos de configuração que só aparecem em produção na Vercel.

A Vercel roda o Django em funções serverless com disco temporário: SQLite e
arquivos em /tmp somem a cada novo deploy ou reinício da função.
"""
import os

from django.conf import settings
from django.core.checks import Warning, register


@register()
def vercel_storage_check(app_configs, **kwargs):
    if os.environ.get("VERCEL", "").strip() != "1":
        return []
    issues = []
    engine = settings.DATABASES.get("default", {}).get("ENGINE", "")
    if "sqlite" in engine:
        issues.append(Warning(
            "Banco SQLite na Vercel: os dados são perdidos a cada deploy/reinício.",
            hint="Defina DATABASE_URL (ou POSTGRES_URL) com um Postgres gerenciado (Neon, Supabase etc.).",
            id="scallora.W001",
        ))
    temp_dirs = {
        "MEDIA_ROOT": getattr(settings, "MEDIA_ROOT", ""),
        "REPORTS_PRIVATE_ROOT": getattr(settings, "REPORTS_PRIVATE_ROOT", ""),
    }
    for name, path in temp_dirs.items():
        if str(path).replace("\\", "/").startswith("/tmp"):
            issues.append(Warning(
                f"{name} aponta para {path}: arquivos enviados/gerados somem a cada deploy na Vercel.",
                hint="Use um armazenamento externo (S3, Cloudflare R2, Supabase Storage, Vercel Blob).",
                id="scallora.W002",
            ))
    return issues
