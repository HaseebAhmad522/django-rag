from rest_framework import serializers

from .models import Document, QueryLog
from .services.document_parser import validate_upload


class DocumentSerializer(serializers.ModelSerializer):
    filename = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "filename",
            "file",
            "file_type",
            "source",
            "content",
            "indexed",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "filename",
            "file",
            "file_type",
            "source",
            "content",
            "indexed",
            "created_at",
            "updated_at",
        ]

    def get_filename(self, obj):
        if obj.file:
            return obj.file.name.split("/")[-1]
        return obj.source or ""


class DocumentUploadSerializer(serializers.Serializer):
    """Multipart file upload (any format except blocked executables)."""

    file = serializers.FileField()
    title = serializers.CharField(required=False, allow_blank=True, max_length=255)
    auto_index = serializers.BooleanField(default=True)

    def validate_file(self, value):
        try:
            validate_upload(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return value


class QuerySerializer(serializers.Serializer):
    question = serializers.CharField()
    document_id = serializers.IntegerField(required=False, allow_null=True)
    top_k = serializers.IntegerField(required=False, min_value=1, max_value=20)


class QueryLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = QueryLog
        fields = ["id", "question", "answer", "sources_used", "created_at"]
