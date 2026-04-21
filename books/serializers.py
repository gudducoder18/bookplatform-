from rest_framework import serializers
from .models import Book

class BookListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ['id', 'title', 'author', 'rating', 'num_reviews',
                  'price', 'genre', 'ai_genre', 'cover_image', 'book_url',
                  'ai_sentiment', 'ai_sentiment_score']

class BookDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = '__all__'
