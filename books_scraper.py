# TODO: FIX Categories, either get category from each book's page, or scrape the category pages instead of catalogue pages

import requests
from bs4 import BeautifulSoup
import csv
import json
import time
from urllib.parse import urljoin
try:
    import lxml  # just to check if it's installed
    PARSER = "lxml" # Lets see if this is any faster than html.parser
except ImportError:
    PARSER = "html.parser"

# -------------------------------------
# Constants and configuration
# -------------------------------------
SITE_BASE = "http://books.toscrape.com/catalogue/" # Base site URL
BASE_URL = SITE_BASE + "page-{}.html" # Page URL pattern, relative to SITE_BASE .format(page_num)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64, x64)"}
OUTPUT_CSV = "books.csv"
OUTPUT_JSON = "books.json"
DELAY = 1 # Seconds to wait between requests (to be polite)
TOP_N = 10 # Number of top items to display in analysis

# Category is not available on the catalogue page,
# so we perform an additional request per book to extract it
# from the breadcrumb on the product page.
# NOTE: This increases request count significantly (N+1 problem),
# but ensures data completeness for this project.
FETCH_CATEGORY = True
MAX_PAGES_TO_SCRAPE = 100 # Scraping all 50 pages takes quite a long time (7-8mins) when we add in the polite delay, so lets limit it (if we want)




# -------------------------------------
# Helper: Convert rating text -> number
#--------------------------------------
def parse_rating(rating_word):
    ratings = {
        "One": 1,
        "Two": 2,
        "Three": 3,
        "Four": 4,
        "Five": 5
    }
    return ratings.get(rating_word, 0)


# -------------------------------------
# Helper: Convert number to text again (for report mainly)
#--------------------------------------
def rating_to_word(rating_num):
    " Convert numeric rating (1-5) back to word form."
    ratings = {
        1: "One",
        2: "Two",
        3: "Three",
        4: "Four",
        5: "Five"
    }
    return ratings.get(rating_num, "Unknown")


# -------------------------------------
# Helper: Convert price string -> float
# -------------------------------------
def parse_price(price_text):
    # remove any non-numeric characters except dot
    return float(price_text.replace("£", "").strip())


# -------------------------------------
# Helper: Extract category from breadcrumb (NOT CURRENTLY USED)
# -------------------------------------
def extract_category(url):
    # We fetch the individual book page here because the category
    # is not available on the catalogue page. This adds extra requests
    # but ensures accurate data extraction.
    catresp = requests.get(url, headers=HEADERS)
    catresp.encoding = "utf-8" # force UTF-8
    if catresp.status_code != 200:
        print(f"\nFailed to fetch {url}: {catresp.status_code}")
        return None
    
    catsoup = BeautifulSoup(catresp.text, PARSER)
    breadcrumb = catsoup.find("ul", class_="breadcrumb")
    if breadcrumb:
        # The first <li> is "Home", second <li> is "Books", third is the category
        li_elements = breadcrumb.find_all("li")
        if len(li_elements) > 2:
            return li_elements[2].a.get_text(strip=True)
    return None


# -------------------------------------
# Helper: Reusable function to  more easily deconstruct what code is doing
# -------------------------------------
def get_text_or_none(element):
    # return stripped text if it exists, otherwise return None
    return element.get_text(strip=True) if element else None


# -----------------------------
# Scrape a single page of books
# -----------------------------
def scrape_page(url):
    # Return a list of books from one page
    bookresp = requests.get(url, headers=HEADERS)
    bookresp.encoding = "utf-8" # force UTF-8
    if bookresp.status_code != 200:
        print(f"\nFailed to fetch {url}: {bookresp.status_code}")
        return None
    
    soup = BeautifulSoup(bookresp.text, PARSER)
    books = soup.find_all("article", class_="product_pod")
    results = []

    # Extract category from page heading once
    # page_category = get_text_or_none(soup.find("h1"))


    for book in books:
        # Title
        title = book.h3.a["title"]

        # Book URL (relative -> absolute)
        relative_url = book.h3.a["href"]
        book_url = urljoin(SITE_BASE, relative_url)

        # Price (as a float)
        price = parse_price(book.find("p", class_="price_color").text)

        # Availability text
        availability = book.find("p", class_="instock availability").text.strip()

        # Rating will be parsed
        rating_tag = book.find("p", class_="star-rating")
        rating_word = None
        if rating_tag:
            classes = rating_tag["class"]
            rating_word = next((c for c in classes if c != "star-rating"), None)
            # only send the class word that we need from the class text

        rating = parse_rating(rating_word)

        # Image URL
        img_tag = book.find("img")
        # should we write a helper function for this also?
        image_url = urljoin(SITE_BASE, img_tag["src"]) if img_tag else None

        # Category is not available on the catalogue page,
        # so we perform an additional request per book to extract it
        # from the breadcrumb on the product page.
        # NOTE: This increases request count significantly (N+1 problem),
        # but ensures data completeness for this project.
        if FETCH_CATEGORY:
            category_tag = book.find("a")
            category_url = urljoin(SITE_BASE, category_tag["href"]) if category_tag else None
            category = extract_category(category_url)
        else:
            category = None


        # Append the book as a dictionary
        results.append({
             "title": title,
             "price": price,
             "availability": availability,
             "rating": rating,
             "category": category,
             "image_url": image_url,
             "book_url": book_url
        })

    return results


# -----------------------------
# Main scraping loop
# -----------------------------
def scrape_all_pages():
    # loop through all catalogue pages until no more books are found.
    all_books = []
    page_num = 1

    while True:
        # format adds in the page value into the {} in the constant
        url = BASE_URL.format(page_num)
        print(f"Scraping page {page_num}...")
        page_books = scrape_page(url)
        if page_books is None:
            print("\nStopping due to request failure.")
            # No books found, liekly reached the last page
            break
        if len(page_books) == 0:
            print("\nNo more books found.")
            break
        
        all_books.extend(page_books)
        if page_num >= MAX_PAGES_TO_SCRAPE:
            break
        page_num += 1
        time.sleep(DELAY) # Polite delay

    return all_books


# -----------------------------
# Save results to CSV and JSON
# -----------------------------
def save_results(books):
    # CSV
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
             f,
             fieldnames=["title", "price", "availability", "rating", "category", "image_url", "book_url"],
             quoting=csv.QUOTE_ALL # <-- force all fields to be quoted, regardless commas
             )
        writer.writeheader()
        for book in books:
            writer.writerow(book)

    # JSON
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
                json.dump(books, f, ensure_ascii=False, indent=4)


# -----------------------------
# Top-N analysis. Display top N most expensive, cheapest and highest-rated books
# Consider storing the price data as a float rather than text, I suspect the sorting by price
# only works at the moment due to all data values being >10 and <100 GBP so the alphabetic 
# sort still works on price, 9.87 might sort as 'more expensive' than 89.87 otherwise. For 
# this demo, the sorting is sufficient for now, but it could be changed in the future with a 
# little more work...
# -----------------------------
def top_n_analysis(books, n=TOP_N):
    # Most expensive books
    sorted_books = sorted(books, key=lambda x: x["price"], reverse=True)[:n]
    print(f"\nTop {n} most expensive books:")
    for c, b in enumerate(sorted_books, start=1):
        print(f"{c}: {b['title']} | Price: £{b['price']} | Category: {b['category']}")

    # Cheapest books report
    sorted_books = sorted(books, key=lambda x: x["price"], reverse=False)[:n]
    print(f"\nTop {n} cheapest books:")
    for c, b in enumerate(sorted_books, start=1):
        c += 1
        print(f"{c}: {b['title']} | Price: £{b['price']} | Category: {b['category']}")
    
    # Top rated books
    sorted_books = sorted(books, key=lambda x: x["rating"], reverse=True)[:n]
    print(f"\nTop {n} rated books:")
    for c, b in enumerate(sorted_books, start=1):
         rating_word = rating_to_word(b["rating"])
         print(f"{c}: {b['title']} | Price: £{b['price']} | Rating: {rating_word} ({b['rating']}/5) | Category: {b['category']}")


    # Bottom rated AND out of stock books, with fallbacks.
    # First lets apply a filter to not get book marked as "In Stock", then we will sort them by rating
    low_stock_books = [
        b for b in books
        if "In stock" not in b["availability"]
    ]
    if low_stock_books:
        print(f"\nLowest {n} rated books - OUT OF STOCK ONLY")
    else:
        print(f"\nNo OUT OF STOCK books found")
        print(f"Lowest {n} rated books - IN STOCK")
        low_stock_books = books
    
    # Sort by rating
    sorted_books = sorted(low_stock_books, key=lambda x: x["rating"])[:n]

    for c, b in enumerate(sorted_books, start=1):
        rating_word = rating_to_word(b["rating"])
        print(f"{c}: {b['title']} | Price: £{b['price']} | Rating: {rating_word} ({b['rating']}/5) | Availability: {b['availability']}")


    # Most OVERPRICED, LOW-RATED books
    # Sort first by rating, then by price
    sorted_books = sorted(books, key=lambda x: (x["rating"], -x["price"]))[:n]

    print(f"\nLowest-rated, most-expensive books")
    for c, b in enumerate(sorted_books, start=1):
        rating_word = rating_to_word(b["rating"])
        print(f"{c}: {b['title']} | Price: £{b['price']} | Rating: {rating_word} ({b['rating']}/5)")




# -----------------------------
# Main entry point
# -----------------------------
if __name__ == "__main__":
    print("\nBeginning scraping. possibly ~50 pages expected, please be patient!")

    start_time = time.time() # start timer
    
    books = scrape_all_pages()

    end_time = time.time() # end timer
    elapsed_time = end_time - start_time

    print(f"\nScraped {len(books)} books in total.")
    save_results(books)
    print(f"\nResults saved to {OUTPUT_CSV} and {OUTPUT_JSON}")
    top_n_analysis(books)

    # Print elapsed time in minutes and seconds
    minutes, seconds = divmod(elapsed_time, 60)
    print(f"\nTotal execution time: {int(minutes)}m {int(seconds)}s")
