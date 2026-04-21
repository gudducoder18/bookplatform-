from django.db import models

class Book(models.Model):
    title = models.CharField(max_length=500)
    author = models.CharField(max_length=300, default='Unknown')
    rating = models.FloatField(null=True, blank=True)
    num_reviews = models.IntegerField(default=0)
    price = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    genre = models.CharField(max_length=200, blank=True)
    book_url = models.URLField(max_length=1000, blank=True)
    cover_image = models.URLField(max_length=1000, blank=True)
    # AI-generated fields (cached)
    ai_summary = models.TextField(blank=True)
    ai_genre = models.CharField(max_length=200, blank=True)
    ai_sentiment = models.CharField(max_length=100, blank=True)
    ai_sentiment_score = models.FloatField(null=True, blank=True)
    # Embeddings stored flag
    embedded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-rating', 'title']
