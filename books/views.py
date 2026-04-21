import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import Book
from .serializers import BookListSerializer, BookDetailSerializer
from .scraper import scrape_books
from .ai_engine import (generate_summary, classify_genre, analyze_sentiment,
                         embed_book, get_recommendations, rag_query)

logger = logging.getLogger(__name__)


class BookListView(APIView):
    """GET /api/books/ — list all books with optional filtering."""
    def get(self, request):
        books = Book.objects.all()
        # Filters
        genre = request.query_params.get('genre')
        search = request.query_params.get('search')
        sort = request.query_params.get('sort', '-rating')

        if genre:
            books = books.filter(ai_genre__icontains=genre)
        if search:
            from django.db.models import Q
            books = books.filter(
                Q(title__icontains=search) |
                Q(author__icontains=search) |
                Q(description__icontains=search)
            )
        try:
            books = books.order_by(sort)
        except:
            books = books.order_by('-rating')

        serializer = BookListSerializer(books, many=True)
        return Response({
            'count': books.count(),
            'results': serializer.data
        })


class BookDetailView(APIView):
    """GET /api/books/<id>/ — full book details with AI insights."""
    def get(self, request, pk):
        book = get_object_or_404(Book, pk=pk)

        # Generate AI insights on demand (cached after first call)
        generate_summary(book)
        classify_genre(book)
        analyze_sentiment(book)
        embed_book(book)

        serializer = BookDetailSerializer(book)
        return Response(serializer.data)


class BookRecommendView(APIView):
    """GET /api/books/<id>/recommend/ — similar books."""
    def get(self, request, pk):
        book = get_object_or_404(Book, pk=pk)
        recs = get_recommendations(book, n=6)
        serializer = BookListSerializer(recs, many=True)
        return Response({
            'book_id': pk,
            'book_title': book.title,
            'recommendations': serializer.data
        })


class ScrapeView(APIView):
    """POST /api/scrape/ — trigger scraping pipeline."""
    def post(self, request):
        max_pages = int(request.data.get('max_pages', 3))
        max_pages = min(max_pages, 10)  # cap at 10 pages

        try:
            scraped = scrape_books(max_pages=max_pages)
        except Exception as e:
            return Response({'error': str(e)}, status=500)

        created, updated = 0, 0
        for b in scraped:
            obj, was_created = Book.objects.get_or_create(
                title=b['title'],
                defaults={
                    'author': b.get('author', 'Unknown'),
                    'rating': b.get('rating'),
                    'num_reviews': b.get('num_reviews', 0),
                    'price': b.get('price', ''),
                    'description': b.get('description', ''),
                    'genre': b.get('genre', ''),
                    'book_url': b.get('book_url', ''),
                    'cover_image': b.get('cover_image', ''),
                }
            )
            if was_created:
                created += 1
            else:
                updated += 1

        return Response({
            'message': f'Scraping complete. {created} new books added, {updated} already existed.',
            'total_in_db': Book.objects.count(),
        })


class AskView(APIView):
    """POST /api/ask/ — RAG question answering."""
    def post(self, request):
        question = request.data.get('question', '').strip()
        if not question:
            return Response({'error': 'Question is required'}, status=400)
        if len(question) > 500:
            return Response({'error': 'Question too long (max 500 chars)'}, status=400)

        result = rag_query(question)
        return Response(result)


class GenreListView(APIView):
    """GET /api/genres/ — list all available genres."""
    def get(self, request):
        from django.db.models import Count
        genres = (Book.objects
                  .exclude(ai_genre='')
                  .values('ai_genre')
                  .annotate(count=Count('id'))
                  .order_by('-count'))
        return Response(list(genres))


class StatsView(APIView):
    """GET /api/stats/ — dashboard stats."""
    def get(self, request):
        from django.db.models import Avg
        total = Book.objects.count()
        avg_rating = Book.objects.aggregate(avg=Avg('rating'))['avg']
        genres = Book.objects.exclude(ai_genre='').values('ai_genre').distinct().count()
        with_summary = Book.objects.exclude(ai_summary='').count()
        return Response({
            'total_books': total,
            'avg_rating': round(avg_rating, 2) if avg_rating else 0,
            'genres_count': genres,
            'books_with_ai_insights': with_summary,
        })
