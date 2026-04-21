# BookIntel — Backend (Django REST Framework)

## Quick Start

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set Anthropic API key (optional — falls back to rule-based if absent)
export ANTHROPIC_API_KEY=sk-ant-...    # Windows: set ANTHROPIC_API_KEY=sk-ant-...

# 4. Run database migrations
python manage.py migrate

# 5. Seed demo data (20 books with AI insights pre-loaded)
python seed.py

# 6. Start the server
python manage.py runserver

# Server runs at: http://localhost:8000
```

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| GET | /api/books/ | List all books. Params: ?search= ?genre= ?sort= |
| GET | /api/books/:id/ | Book detail + AI insights (cached) |
| GET | /api/books/:id/recommend/ | Similar books via vector search |
| POST | /api/scrape/ | Scrape books.toscrape.com. Body: {"max_pages": 3} |
| POST | /api/ask/ | RAG query. Body: {"question": "..."} |
| GET | /api/genres/ | All genres with counts |
| GET | /api/stats/ | Dashboard statistics |

## Sample Q&A

**Q:** What are good fantasy books?  
**A:** The Lord of the Rings and Harry Potter are top-rated fantasy books in the collection...

**Q:** Recommend something dark and atmospheric  
**A:** 1984 by Orwell (Dark sentiment, 0.20 positivity) and The Shining by King are excellent choices...
