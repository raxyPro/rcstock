import yfinance as yf
import pandas as pd

def get_stock_news(ticker_symbol):
    """
    Fetches and prints the latest news headlines for a given stock ticker.

    Args:
        ticker_symbol (str): The stock ticker symbol (e.g., 'AAPL' for Apple).
    """
    try:
        # Create a Ticker object for the specified stock
        stock = yf.Ticker(ticker_symbol)

        # Get news for the stock
        news_data = stock.news
        
        if not news_data:
            print(f"No news found for {ticker_symbol}.")
            return

        print(f"--- Latest News for {ticker_symbol.upper()} ---")
        #cls
        print(f"Total Articles Found: {(news_data)}")
        # Iterate through the news articles and print key details
        print(f"Total Articles Found: {len(news_data)}")
        for article in news_data:
            # Some APIs nest the actual content in a 'content' key
            content = article.get('content', article)
            title = content.get('title', 'No Title Available')
            publisher = article.get('publisher', 'Unknown Publisher')
            link = content.get('link', article.get('link', 'No Link Available'))
            pub_date = content.get('pubDate', 'No Date Available')

            print(f"\nTitle: {title}")
            print(f"Publisher: {publisher}")
            print(f"Published: {pub_date}")
            print(f"Link: {link}")
            print("-" * 20)
            
    except Exception as e:
        print(f"An error occurred: {e}")

# --- Example Usage ---
if __name__ == "__main__":
    stock_ticker = "RELIANCE.NS"  # Replace with the stock you want to get news for
    get_stock_news(stock_ticker)

    print("\n\n--- Another Example ---")
    stock_ticker_2 = "TATAMOTORS.NS"
    get_stock_news(stock_ticker_2)



    