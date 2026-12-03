"""Remove o arquivo privado quando o registro ou a conta é excluído."""
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .models import PDFReport


@receiver(pre_delete, sender=PDFReport)
def delete_private_pdf_file(sender, instance, **kwargs):
    if instance.file and instance.file.name:
        instance.file.delete(save=False)
