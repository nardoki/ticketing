from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="events",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, db_index=True)
    venue = models.CharField(max_length=255)
    start_time = models.DateTimeField(db_index=True)
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    image = models.ImageField(upload_to="events/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_time", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="event_end_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.status})"


class TicketType(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="ticket_types",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    total_quantity = models.PositiveIntegerField()
    sold_count = models.PositiveIntegerField(default=0)
    max_per_purchase = models.PositiveIntegerField(default=10)
    sale_start = models.DateTimeField()
    sale_end = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["price", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(sold_count__lte=F("total_quantity")),
                name="ticket_type_sold_lte_total",
            ),
            models.CheckConstraint(
                condition=Q(price__gte=Decimal("0.00")),
                name="ticket_type_price_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(max_per_purchase__gte=1),
                name="ticket_type_max_per_purchase_gte_1",
            ),
            models.CheckConstraint(
                condition=Q(sale_end__gt=F("sale_start")),
                name="ticket_type_sale_end_after_start",
            ),
        ]

    @property
    def remaining(self) -> int:
        return max(0, self.total_quantity - self.sold_count)

    def __str__(self):
        return f"{self.event.title} - {self.name}"


class StaffAssignment(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="staff_assignments",
    )
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="assigned_staff_records",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "staff"],
                name="unique_event_staff_assignment",
            ),
        ]

    def __str__(self):
        return f"{self.staff.email} -> {self.event.title}"
