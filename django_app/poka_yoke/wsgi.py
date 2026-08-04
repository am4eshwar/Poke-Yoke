""" WSGI config for poka_yoke project. """


import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "poka_yoke.settings")

application = get_wsgi_application()
