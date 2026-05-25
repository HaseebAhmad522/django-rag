from django.shortcuts import render
from django.views import View
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from .models import Document, QueryLog
from .serializers import (
    DocumentSerializer,
    DocumentUploadSerializer,
    QueryLogSerializer,
    QuerySerializer,
)
from .services import index_document, query_rag
from .services.document_parser import extract_text_from_upload, get_file_type_label
from .services.rag_pipeline import clear_document_index


class HomeView(View):
    def get(self, request):
        return render(request, "rag/home.html")


class DocumentViewSet(viewsets.ModelViewSet):
    """Upload PDF/TXT/CSV files and index them in Pinecone."""

    queryset = Document.objects.all()
    http_method_names = ["get", "post", "delete", "head", "options"]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_class(self):
        if self.action == "create":
            return DocumentUploadSerializer
        return DocumentSerializer

    def create(self, request, *args, **kwargs):
        if "file" not in request.FILES:
            return Response(
                {
                    "detail": (
                        "Upload a file using multipart/form-data. "
                        "Field name must be 'file'. Any format is accepted "
                        "(PDF, Word, Excel, PowerPoint, text, CSV, JSON, HTML, etc.)."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        auto_index = serializer.validated_data.get("auto_index", True)
        title = serializer.validated_data.get("title") or uploaded_file.name

        try:
            content = extract_text_from_upload(uploaded_file)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        uploaded_file.seek(0)
        file_type = get_file_type_label(uploaded_file)

        document = Document.objects.create(
            title=title,
            file=uploaded_file,
            file_type=file_type,
            source=uploaded_file.name,
            content=content,
        )

        result = {"document": DocumentSerializer(document).data}
        if auto_index:
            try:
                index_result = index_document(document)
                document.refresh_from_db()
                result["indexing"] = index_result
                result["document"] = DocumentSerializer(document).data
            except Exception as exc:
                return Response(
                    {
                        "document": result["document"],
                        "error": str(exc),
                        "detail": "File saved but indexing failed.",
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

        return Response(result, status=status.HTTP_201_CREATED)

    def destroy(self, request, *args, **kwargs):
        document = self.get_object()
        if document.indexed:
            clear_document_index(document)
        stored_file = document.file
        document.delete()
        if stored_file:
            stored_file.delete(save=False)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def index(self, request, pk=None):
        document = self.get_object()
        try:
            result = index_document(document)
            document.refresh_from_db()
            return Response(
                {
                    "document": DocumentSerializer(document).data,
                    "indexing": result,
                }
            )
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class QueryViewSet(viewsets.ViewSet):
    """RAG query endpoint (POST only)."""

    def create(self, request):
        serializer = QuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            result = query_rag(
                question=data["question"],
                document_id=data.get("document_id"),
                top_k=data.get("top_k"),
            )
            return Response(result, status=status.HTTP_200_OK)
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class QueryLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only list of recent RAG queries."""

    serializer_class = QueryLogSerializer

    def get_queryset(self):
        return QueryLog.objects.all()[:50]
