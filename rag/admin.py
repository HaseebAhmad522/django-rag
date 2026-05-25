from django.contrib import admin

from .models import Document, DocumentChunk, QueryLog


class DocumentChunkInline(admin.TabularInline):
    model = DocumentChunk
    extra = 0
    readonly_fields = ("chunk_index", "pinecone_id", "token_count", "created_at")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "file_type", "indexed", "source", "created_at")
    list_filter = ("indexed",)
    search_fields = ("title", "content", "source")
    inlines = [DocumentChunkInline]


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ("question", "created_at")
    readonly_fields = ("question", "answer", "sources_used", "created_at")
