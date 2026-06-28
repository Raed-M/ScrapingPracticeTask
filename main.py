import asyncio
import csv
import json
import re

from crawlee import Request
from crawlee.crawlers import BeautifulSoupCrawler, BeautifulSoupCrawlingContext
from crawlee.router import Router

# routers identify types of pages, e.g.: product (detail) pages containing a books information...
# ... or navigation/listing pages. Forwards the processing of each page to the corresponding function.
router = Router[BeautifulSoupCrawlingContext]()

# a list of dictionaries. apparently, ": list[dict]" is called type hinting, which does not change...
# ...how the code functions, it just acts as explicit documentation for programmers and code editors.
books: list[dict] = []


@router.handler('listing')
async def listing_handler(context: BeautifulSoupCrawlingContext) -> None:
    context.log.info(f'Processing listing page: {context.request.url}')

    # Find links to individual books and add them to the queue as 'detail' pages
    await context.enqueue_links(
        selector='article.product_pod h3 > a',
        label='detail',
    )

    # Find the "Next" page button and add it to the queue as another 'listing' page
    await context.enqueue_links(
        selector='li.next > a',
        label='listing',
    )


@router.handler('detail')
async def detail_handler(context: BeautifulSoupCrawlingContext) -> None:
    context.log.info(f'Extracting book from: {context.request.url}')

    title = context.soup.select_one('div.product_main h1').get_text(strip=True)
    price = context.soup.select_one('p.price_color').get_text(strip=True)

    rating_tag = context.soup.select_one('p.star-rating')
    rating_text = rating_tag['class'][1] + " Stars" if rating_tag else 'N/A'

    genre_tag = context.soup.select('ul.breadcrumb li')
    genre = genre_tag[2].get_text(strip=True) if len(genre_tag) >= 3 else None

    description_tag = context.soup.select_one('#product_description + p')
    description = description_tag.get_text(strip=True) if description_tag else None

    availability_text = context.soup.select_one('p.instock.availability').get_text(strip=True)

    is_in_stock = 'In stock' in availability_text

    # Extract just the digit from a string like "In stock (22 available)"
    stock_match = re.search(r'\d+', availability_text)
    quantity_available = int(stock_match.group()) if stock_match else 0

    # reading the table in the product page
    table_data = {}
    for row in context.soup.select('table.table-striped tr'):
        # 2 columns, the first is the header, and the second is the value.
        th = row.select_one('th')
        td = row.select_one('td')

        if th and td:
            # if both are not none, they are added to a dictionary.
            key = th.get_text(strip=True).lower()
            val = td.get_text(strip=True)
            table_data[key] = val

    # The table contains data that we extracted earlier.
    # select only the new and relevant data.
    upc = table_data.get('upc')
    price_incl_tax = table_data.get('price (incl. tax)')
    tax = table_data.get('tax')
    product_type = table_data.get('product type')

    # store 0 if there isn't a 'number of reviews' key.
    reviews_text = table_data.get('number of reviews', '0')
    number_of_reviews = int(reviews_text) if reviews_text.isdigit() else 0

    # append this dictionary to the list of books.
    book_dict = {
        'title': title,
        'genre': genre,
        'price': price,
        'rating': rating_text,
        'price_incl_tax': price_incl_tax,
        'tax': tax,
        'is_in_stock': is_in_stock,
        'quantity_available': quantity_available,
        'upc': upc,
        'product_type': product_type,
        'number_of_reviews': number_of_reviews,
        'description': description,
    }

    books.append(book_dict)


async def main() -> None:
    # The crawler manages the networks, handles downloads, and keeps the entire system running smoothly.
    crawler = BeautifulSoupCrawler(
        request_handler=router,
        parser='html.parser',
        # max_requests_per_crawl=10
    )

    initial_request = Request.from_url(
        url='https://books.toscrape.com/index.html',
        label='listing',
    )

    # Pass the Request object inside the execution list
    await crawler.run([initial_request])

    # Save to disk with updated target column schema maps
    columns = [
        'title', 'genre', 'price', 'rating', 'price_incl_tax', 'tax',
        'is_in_stock', 'quantity_available', 'upc',
        'product_type', 'number_of_reviews', 'description'
    ]

    with open('books.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(books)

    with open('books.json', 'w', encoding='utf-8') as f:
        json.dump(books, f, indent=4, ensure_ascii=False)

    print(f'\nFinished! Saved {len(books)} books to books_detailed.csv')


if __name__ == '__main__':
    asyncio.run(main())

