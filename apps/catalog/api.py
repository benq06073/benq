from rest_framework import serializers, viewsets

from apps.catalog.models import Listing


class ListingSerializer(serializers.ModelSerializer):
    brand = serializers.CharField(source="brand.name", read_only=True)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)
    repair_label = serializers.CharField(source="get_repair_status_display", read_only=True)
    registry_label = serializers.CharField(source="get_registry_status_display", read_only=True)
    url = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "slug",
            "brand",
            "model_name",
            "storage_gb",
            "ram_gb",
            "color",
            "condition",
            "condition_label",
            "battery_health",
            "repair_label",
            "registry_label",
            "price",
            "city",
            "is_featured",
            "published_at",
            "url",
        ]

    def get_url(self, obj):
        request = self.context.get("request")
        path = obj.get_absolute_url()
        if request is None:
            return path
        return request.build_absolute_uri(path)


class ListingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ListingSerializer
    queryset = Listing.objects.public()
    lookup_field = "slug"
