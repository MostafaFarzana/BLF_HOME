"""
WSGI config for SmartHome project.
Exports both `application` (standard WSGI) and `app` (Vercel Python runtime convention).
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()
app = application
