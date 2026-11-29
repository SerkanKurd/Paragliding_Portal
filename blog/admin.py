from django.contrib import admin

from . import models


@admin.register(models.Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "time", "isupdate")
    list_filter = ("isupdate",)
    search_fields = ("title", "author")
