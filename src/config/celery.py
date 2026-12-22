import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("delivery")
app.conf.broker_transport_options = {"confirm_publish": True}
app.autodiscover_tasks()
