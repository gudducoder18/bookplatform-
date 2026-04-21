from django.urls import path, include
from django.http import JsonResponse


def root(request):
    return JsonResponse({
        "message": "BookIntel API is running!",
        "version": "1.0",
        "frontend": "http://localhost:3000",
        "endpoints": {
            "books":           "GET  /api/books/",
            "book_detail":     "GET  /api/books/:id/",
            "recommendations": "GET  /api/books/:id/recommend/",
            "scrape":          "POST /api/scrape/",
            "ask":             "POST /api/ask/",
            "genres":          "GET  /api/genres/",
            "stats":           "GET  /api/stats/",
        }
    })


urlpatterns = [
    path('', root),
    path('api/', include('books.urls')),
]