from django.db import models


class Document(models.Model):
    """Source document stored in Django DB; vectors live in Pinecone."""

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="documents/", blank=True, null=True)
    file_type = models.CharField(
        max_length=32,
        blank=True,
        help_text="File extension label, e.g. pdf, docx, txt",
    )
    source = models.CharField(
        max_length=512,
        blank=True,
        help_text="Original uploaded filename",
    )
    content = models.TextField(help_text="Text extracted from the uploaded file")
    indexed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class DocumentChunk(models.Model):
    """Chunk metadata synced with Pinecone vector IDs."""

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="chunks",
    )
    chunk_index = models.PositiveIntegerField()
    text = models.TextField()
    pinecone_id = models.CharField(max_length=128, unique=True)
    token_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document", "chunk_index"]
        unique_together = [["document", "chunk_index"]]

    def __str__(self):
        return f"{self.document.title} [#{self.chunk_index}]"


class QueryLog(models.Model):
    """Optional audit log for RAG queries."""

    question = models.TextField()
    answer = models.TextField(blank=True)
    sources_used = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
