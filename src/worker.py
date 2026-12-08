import os

from django.core.wsgi import get_wsgi_application
from workers import wsgi

# The Workers runtime always has an event loop running, and Django refuses
# synchronous ORM calls when it detects one. The WSGI app runs synchronously on
# a single thread here, so disabling that guard is safe.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "BranePhotography.settings")

app = get_wsgi_application()

Default = wsgi.entrypoint(app)
