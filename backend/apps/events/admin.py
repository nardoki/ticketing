from django.contrib import admin
from apps.events.models import Event, StaffAssignment, TicketType

admin.site.register(Event)
admin.site.register(TicketType)
admin.site.register(StaffAssignment)
