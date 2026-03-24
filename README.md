# Books to Scrape Scraper

A Python scraper for [books.toscrape.com](http://books.toscrape.com/) that extracts book details, categories, ratings, availability, and generates reports.

## Features

- Scrape title, price, availability, rating, category, image URL, and book URL
- CSV and JSON export with all fields quoted
- Top-N analysis reports:
  - Most expensive books
  - Cheapest books
  - Highest rated books
  - Lowest rated out-of-stock books
  - Most overpriced low-rated books
- Timer to show total scraping time
- Configurable polite delays to respect site traffic
- Category extraction via per-book page lookup

## Requirements

- Python 3.8+
- `requests`
- `beautifulsoup4`
- Optional: `lxml` (faster HTML parsing)

Install dependencies:

```bash
pip install -r requirements.txt
