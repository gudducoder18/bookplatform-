from django.urls import path
from . import views

urlpatterns = [
    path('books/', views.BookListView.as_view(), name='book-list'),
    path('books/<int:pk>/', views.BookDetailView.as_view(), name='book-detail'),
    path('books/<int:pk>/recommend/', views.BookRecommendView.as_view(), name='book-recommend'),
    path('scrape/', views.ScrapeView.as_view(), name='scrape'),
    path('ask/', views.AskView.as_view(), name='ask'),
    path('genres/', views.GenreListView.as_view(), name='genres'),
    path('stats/', views.StatsView.as_view(), name='stats'),
]
