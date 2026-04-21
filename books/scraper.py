"""
Scraper for books.toscrape.com
Collects: title, rating, price, cover image, genre, description, book URL
"""
import requests
from bs4 import BeautifulSoup
import time
import logging

logger = logging.getLogger(__name__)

BASE_URL = "https://books.toscrape.com"

RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

def scrape_book_detail(book_url):
    """Scrape full details of a single book page."""
    try:
        resp = requests.get(book_url, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'html.parser')

        # Description
        desc_tag = soup.find('div', id='product_description')
        description = ""
        if desc_tag:
            p = desc_tag.find_next_sibling('p')
            if p:
                description = p.get_text(strip=True)

        # Genre (breadcrumb)
        breadcrumb = soup.find('ul', class_='breadcrumb')
        genre = ""
        if breadcrumb:
            items = breadcrumb.find_all('li')
            if len(items) >= 3:
                genre = items[2].get_text(strip=True)

        # Table info
        table = soup.find('table', class_='table-striped')
        num_reviews = 0
        if table:
            rows = table.find_all('tr')
            for row in rows:
                th = row.find('th')
                td = row.find('td')
                if th and td and 'Number of reviews' in th.text:
                    try:
                        num_reviews = int(td.text.strip())
                    except:
                        pass

        return {
            'description': description,
            'genre': genre,
            'num_reviews': num_reviews,
        }
    except Exception as e:
        logger.error(f"Error scraping book detail {book_url}: {e}")
        return {'description': '', 'genre': '', 'num_reviews': 0}


def scrape_books(max_pages=5):
    """
    Scrape books from books.toscrape.com.
    Returns list of book dicts.
    max_pages: how many catalogue pages to scrape (20 books/page)
    """
    books = []
    page = 1

    while page <= max_pages:
        url = f"{BASE_URL}/catalogue/page-{page}.html"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 404:
                break
            resp.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch page {page}: {e}")
            break

        soup = BeautifulSoup(resp.text, 'html.parser')
        articles = soup.find_all('article', class_='product_pod')

        for article in articles:
            try:
                # Title
                h3 = article.find('h3')
                title_tag = h3.find('a') if h3 else None
                title = title_tag['title'] if title_tag else 'Unknown'

                # Relative URL -> absolute
                rel_url = title_tag['href'].replace('../', '') if title_tag else ''
                book_url = f"{BASE_URL}/catalogue/{rel_url}"

                # Rating
                p_rating = article.find('p', class_='star-rating')
                rating_word = p_rating['class'][1] if p_rating else 'One'
                rating = RATING_MAP.get(rating_word, 1)

                # Price
                price_tag = article.find('p', class_='price_color')
                price = price_tag.text.strip() if price_tag else ''

                # Cover image
                img = article.find('img')
                cover = img['src'].replace('../', '') if img else ''
                if cover:
                    cover = f"{BASE_URL}/{cover}"

                # Fetch detail page
                detail = scrape_book_detail(book_url)
                time.sleep(0.3)  # polite delay

                books.append({
                    'title': title,
                    'rating': rating,
                    'price': price,
                    'cover_image': cover,
                    'book_url': book_url,
                    **detail,
                })
                logger.info(f"Scraped: {title}")
            except Exception as e:
                logger.error(f"Error parsing article: {e}")
                continue

        page += 1
        time.sleep(0.5)

    logger.info(f"Scraped {len(books)} books total")
    return books
