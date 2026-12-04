from django.contrib import admin
from apps.finance.models import (
    FinancialTransaction,
    PayoutAccount,
    PayoutRequest,
    PlatformSettings,
)

admin.site.register(PlatformSettings)
admin.site.register(PayoutAccount)
admin.site.register(PayoutRequest)
admin.site.register(FinancialTransaction)
