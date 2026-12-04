from django.contrib import admin
from apps.accounts.models import OrganizerProfile, User

admin.site.register(User)
admin.site.register(OrganizerProfile)
