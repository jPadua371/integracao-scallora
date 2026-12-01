"""Armazenamento privado de PDFs, sem URL pública de mídia."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.exceptions import ImproperlyConfigured
import os
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateReportStorage(FileSystemStorage):
    """Guarda relatórios fora de MEDIA_ROOT e não publica uma URL."""

    def __init__(self):
        location = os.path.realpath(settings.REPORTS_PRIVATE_ROOT)
        public_roots = [os.path.realpath(settings.MEDIA_ROOT)]
        if getattr(settings, "STATIC_ROOT", None):
            public_roots.append(os.path.realpath(settings.STATIC_ROOT))
        for public_root in public_roots:
            try:
                common_root = os.path.commonpath([location, public_root])
                overlaps_public_root = common_root in {location, public_root}
            except ValueError:
                overlaps_public_root = False
            if overlaps_public_root:
                raise ImproperlyConfigured(
                    "REPORTS_PRIVATE_ROOT não pode ficar dentro de MEDIA_ROOT ou STATIC_ROOT."
                )
        super().__init__(
            location=location,
            base_url="/private-reports-not-served/",
            file_permissions_mode=0o600,
            directory_permissions_mode=0o700,
        )

    def url(self, name):
        raise ValueError("Relatórios privados não possuem URL pública.")
