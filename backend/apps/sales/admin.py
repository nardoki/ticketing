from django.contrib import admin
from apps.sales.models import Booking, BookingItem, CheckIn, Payment, Ticket

admin.site.register(Booking)
admin.site.register(BookingItem)
admin.site.register(Payment)
admin.site.register(Ticket)
admin.site.register(CheckIn)
