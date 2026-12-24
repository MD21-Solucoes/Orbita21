from pathlib import Path
from uuid import uuid4
from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateCertificateStorage(FileSystemStorage):
    def url(self, name):
        raise ValueError("Certificados não possuem URL pública.")


def certificate_storage():
    return PrivateCertificateStorage(location=Path(settings.BASE_DIR) / '.private' / 'certificates', base_url=None, file_permissions_mode=0o600, directory_permissions_mode=0o700)


def certificate_path(instance, filename):
    return f'company-{instance.pk}/{uuid4().hex}{Path(filename).suffix.lower()}'
