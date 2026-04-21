"""Run this script to seed the database with 20 demo books."""
import django, os, sys
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bookplatform.settings')
django.setup()

from books.models import Book
from books.seed_data import BOOKS
from books.ai_engine import embed_book

print("Seeding database...")
for b in BOOKS:
    obj, created = Book.objects.get_or_create(title=b['title'], defaults=b)
    embed_book(obj)
    print(f"  {'✓ Created' if created else '· Exists '}: {obj.title}")

print(f"\n✅ Done! {Book.objects.count()} books in database.")
