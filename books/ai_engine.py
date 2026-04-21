"""
AI Engine: generates insights (summary, genre, sentiment) and runs RAG pipeline.
Uses Anthropic Claude API. Falls back to rule-based if no API key.
Caches results in the DB to avoid repeated calls.
"""
import os
import json
import hashlib
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# ── ChromaDB setup ──────────────────────────────────────────────────────────
try:
    import chromadb
    _chroma_client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)
    _collection = _chroma_client.get_or_create_collection(
        name="books",
        metadata={"hnsw:space": "cosine"}
    )
    CHROMA_OK = True
except Exception as e:
    logger.warning(f"ChromaDB unavailable: {e}")
    CHROMA_OK = False

# ── Simple embedding (hash-based fallback, no heavy ML deps) ─────────────
def _simple_embed(text, dim=128):
    """Fast deterministic pseudo-embedding using repeated hashing."""
    vec = []
    seed = text.encode()
    for i in range(dim):
        h = hashlib.sha256(seed + i.to_bytes(2, 'big')).digest()
        val = (int.from_bytes(h[:4], 'big') / 2**32) * 2 - 1
        vec.append(val)
    # L2-normalise
    norm = sum(x*x for x in vec) ** 0.5 or 1.0
    return [x / norm for x in vec]

def get_embedding(text):
    return _simple_embed(text[:2000])

# ── Anthropic helpers ────────────────────────────────────────────────────────
def _call_claude(prompt, max_tokens=400):
    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}]
        )
        return msg.content[0].text.strip()
    except Exception as e:
        logger.error(f"Claude API error: {e}")
        return None

# ── Rule-based fallbacks ─────────────────────────────────────────────────────
_GENRES = {
    'Mystery': ['detective','murder','crime','mystery','thriller','suspect','clue'],
    'Romance': ['love','heart','romance','kiss','wedding','relationship','passion'],
    'Science Fiction': ['space','robot','future','alien','planet','galaxy','quantum'],
    'Fantasy': ['magic','dragon','wizard','spell','quest','kingdom','elf','sword'],
    'Horror': ['horror','fear','dark','ghost','nightmare','terrify','demon'],
    'Historical': ['century','war','history','ancient','empire','revolution'],
    'Self-Help': ['success','habits','goal','mindset','productivity','growth'],
    'Children': ['children','little','puppy','adventure','friends','school'],
}

def _rule_genre(text):
    t = text.lower()
    scores = {g: sum(1 for w in ws if w in t) for g, ws in _GENRES.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else 'General Fiction'

def _rule_sentiment(text):
    pos = ['wonderful','brilliant','fascinating','excellent','beautiful',
           'inspiring','captivating','remarkable','outstanding','love']
    neg = ['dark','grim','violent','disturbing','tragic','bleak','brutal']
    t = text.lower()
    ps = sum(1 for w in pos if w in t)
    ns = sum(1 for w in neg if w in t)
    if ps > ns:
        return 'Positive', round(0.6 + min(ps*0.05, 0.35), 2)
    elif ns > ps:
        return 'Negative', round(0.2 + min(ns*0.05, 0.25), 2)
    return 'Neutral', 0.5

# ── Public AI functions ──────────────────────────────────────────────────────
def generate_summary(book):
    """Generate or return cached summary."""
    if book.ai_summary:
        return book.ai_summary

    text = book.description or book.title
    prompt = (f"Write a concise 2-3 sentence summary of the book '{book.title}' "
              f"based on this description: {text[:1000]}\n\nSummary:")
    result = _call_claude(prompt, 200)

    if not result:
        # Rule-based fallback: first 2 sentences
        sentences = [s.strip() for s in text.replace('!','.').replace('?','.').split('.') if s.strip()]
        result = '. '.join(sentences[:2]) + '.' if sentences else f"A book titled '{book.title}'."

    book.ai_summary = result
    book.save(update_fields=['ai_summary'])
    return result

def classify_genre(book):
    """Classify genre using AI or rules."""
    if book.ai_genre:
        return book.ai_genre

    text = (book.description or '') + ' ' + (book.genre or '')
    prompt = (f"Classify the genre of '{book.title}' into ONE of: "
              f"Mystery, Romance, Science Fiction, Fantasy, Horror, Historical, "
              f"Self-Help, Children, Literary Fiction, Thriller, Biography.\n"
              f"Description: {text[:800]}\n\nGenre (one word/phrase only):")
    result = _call_claude(prompt, 20)

    if not result:
        result = _rule_genre(text) if text.strip() else (book.genre or 'General Fiction')

    book.ai_genre = result.strip()
    book.save(update_fields=['ai_genre'])
    return book.ai_genre

def analyze_sentiment(book):
    """Analyze sentiment of description."""
    if book.ai_sentiment:
        return book.ai_sentiment, book.ai_sentiment_score

    text = book.description or book.title
    prompt = (f"Analyze the tone/sentiment of this book description in ONE word "
              f"(Positive/Negative/Neutral/Dark/Uplifting/Mysterious/Thrilling):\n"
              f"{text[:800]}\n\nTone:")
    result = _call_claude(prompt, 10)

    if result:
        sentiment = result.strip().split()[0]
        score = 0.75 if sentiment.lower() in ('positive','uplifting') else \
                0.3 if sentiment.lower() in ('negative','dark') else 0.5
    else:
        sentiment, score = _rule_sentiment(text)

    book.ai_sentiment = sentiment
    book.ai_sentiment_score = score
    book.save(update_fields=['ai_sentiment', 'ai_sentiment_score'])
    return sentiment, score

# ── Vector store operations ──────────────────────────────────────────────────
def embed_book(book):
    """Store book embedding in ChromaDB."""
    if not CHROMA_OK or book.embedded:
        return
    text = f"{book.title}. {book.description[:1000]}"
    emb = get_embedding(text)
    _collection.upsert(
        ids=[str(book.id)],
        embeddings=[emb],
        metadatas=[{'title': book.title, 'author': book.author,
                    'genre': book.ai_genre or book.genre, 'book_id': book.id}],
        documents=[text[:500]]
    )
    book.embedded = True
    book.save(update_fields=['embedded'])

def get_recommendations(book, n=5):
    """Find similar books via cosine similarity in ChromaDB."""
    if not CHROMA_OK:
        from .models import Book
        return Book.objects.exclude(id=book.id)[:n]

    text = f"{book.title}. {book.description[:1000]}"
    emb = get_embedding(text)
    try:
        results = _collection.query(
            query_embeddings=[emb],
            n_results=min(n+1, max(_collection.count(), 1)),
            where={"book_id": {"$ne": book.id}} if _collection.count() > 1 else None
        )
        ids = [int(i) for i in results['ids'][0] if int(i) != book.id][:n]
        from .models import Book
        books = {b.id: b for b in Book.objects.filter(id__in=ids)}
        return [books[i] for i in ids if i in books]
    except Exception as e:
        logger.error(f"Recommendation error: {e}")
        from .models import Book
        return list(Book.objects.exclude(id=book.id)[:n])

# ── RAG pipeline ─────────────────────────────────────────────────────────────
def rag_query(question, n_chunks=5):
    """
    Full RAG pipeline:
    1. Embed the question
    2. Retrieve top-N similar book chunks from ChromaDB
    3. Build context
    4. Call LLM with context + question
    5. Return answer + sources
    """
    from .models import Book

    # Step 1: embed question
    q_emb = get_embedding(question)

    # Step 2: retrieve chunks
    sources = []
    context_parts = []

    if CHROMA_OK and _collection.count() > 0:
        try:
            results = _collection.query(
                query_embeddings=[q_emb],
                n_results=min(n_chunks, _collection.count())
            )
            for i, doc_id in enumerate(results['ids'][0]):
                meta = results['metadatas'][0][i]
                doc = results['documents'][0][i]
                distance = results['distances'][0][i] if results.get('distances') else 0.5
                book_id = meta.get('book_id')
                book = Book.objects.filter(id=book_id).first()
                if book:
                    context_parts.append(
                        f"[Book {i+1}: '{book.title}' by {book.author}]\n{doc}"
                    )
                    sources.append({
                        'id': book.id,
                        'title': book.title,
                        'author': book.author,
                        'genre': book.ai_genre or book.genre,
                        'cover_image': book.cover_image,
                        'relevance': round(1 - distance, 2)
                    })
        except Exception as e:
            logger.error(f"ChromaDB query error: {e}")

    # Fallback: keyword search
    if not context_parts:
        words = question.lower().split()
        from django.db.models import Q
        q = Q()
        for w in words[:5]:
            q |= Q(title__icontains=w) | Q(description__icontains=w)
        fallback_books = Book.objects.filter(q)[:n_chunks]
        for book in fallback_books:
            context_parts.append(
                f"[Book: '{book.title}' by {book.author}]\n{book.description[:300]}"
            )
            sources.append({
                'id': book.id,
                'title': book.title,
                'author': book.author,
                'genre': book.ai_genre or book.genre,
                'cover_image': book.cover_image,
                'relevance': 0.5
            })

    context = '\n\n'.join(context_parts) if context_parts else "No books found in the database."

    # Step 3: generate answer
    prompt = f"""You are a knowledgeable book recommendation assistant.
Use ONLY the following book excerpts to answer the question.
Cite books by name when referencing them.

CONTEXT:
{context}

QUESTION: {question}

ANSWER (be helpful and specific, cite book titles):"""

    answer = _call_claude(prompt, 500)

    if not answer:
        # Rule-based fallback answer
        if sources:
            titles = ', '.join(f"'{s['title']}'" for s in sources[:3])
            answer = (f"Based on our collection, here are some relevant books: {titles}. "
                      f"These books match your query about '{question}'.")
        else:
            answer = ("I couldn't find specific books matching your query. "
                      "Try searching for a genre, author, or topic.")

    return {
        'question': question,
        'answer': answer,
        'sources': sources[:5],
        'context_used': len(context_parts)
    }
