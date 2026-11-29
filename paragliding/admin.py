from django.contrib import admin

from . import models

admin.site.register(models.Pilot)
admin.site.register(models.FlightData)
admin.site.register(models.Wing)
admin.site.register(models.Harness)
admin.site.register(models.Reserve)
