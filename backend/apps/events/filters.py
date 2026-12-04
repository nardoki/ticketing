import django_filters

from apps.events.models import Event


class EventFilter(django_filters.FilterSet):
    category = django_filters.CharFilter(field_name="category", lookup_expr="iexact")
    date_from = django_filters.IsoDateTimeFilter(field_name="start_time", lookup_expr="gte")
    date_to = django_filters.IsoDateTimeFilter(field_name="start_time", lookup_expr="lte")
    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")

    class Meta:
        model = Event
        fields = ["category", "date_from", "date_to", "status"]
