#!/usr/bin/env python3
"""
Simple web scraper that fetches and extracts text content from a URL.
Usage: python scraper.py --url <URL> [--timeout SECONDS] [--retries COUNT]
"""

import argparse
import sys
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


def scrape_url(url, timeout=10, retries=3):
    """
    Fetch HTML from URL and extract main text content with enhanced error handling.
    
    Args:
        url (str): The URL to scrape
        timeout (int): Request timeout in seconds (default: 10)
        retries (int): Number of retry attempts for failed requests (default: 3)
        
    Returns:
        str: Extracted text content
        
    Raises:
        requests.exceptions.RequestException: For network-related errors
        ValueError: For invalid URLs or content processing errors
    """
    # Validate URL format
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Invalid URL format: {url}. URL must include scheme (http:// or https://) and domain.")
    
    if parsed.scheme not in ('http', 'https'):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}. Only http:// and https:// are supported.")
    
    # Retry logic for network requests
    last_exception = None
    for attempt in range(retries):
        try:
            # Fetch the HTML content with headers to mimic a browser
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, timeout=timeout, headers=headers, allow_redirects=True)
            
            # Handle HTTP status codes
            if response.status_code == 404:
                raise requests.exceptions.HTTPError(
                    f"404 Not Found: The URL '{url}' does not exist or has been removed."
                )
            elif response.status_code == 403:
                raise requests.exceptions.HTTPError(
                    f"403 Forbidden: Access to '{url}' is denied. The server may be blocking requests."
                )
            elif response.status_code == 429:
                raise requests.exceptions.HTTPError(
                    f"429 Too Many Requests: Rate limit exceeded for '{url}'. Please wait before retrying."
                )
            elif response.status_code >= 500:
                raise requests.exceptions.HTTPError(
                    f"{response.status_code} Server Error: The server at '{url}' encountered an error."
                )
            
            response.raise_for_status()  # Raise an error for any other bad status codes
            
            # Check content type
            content_type = response.headers.get('Content-Type', '').lower()
            if 'text/html' not in content_type and 'text/xml' not in content_type:
                raise ValueError(
                    f"Unsupported content type: {content_type}. Expected HTML or XML content."
                )
            
            # Parse HTML with BeautifulSoup
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(['script', 'style', 'meta', 'link']):
                script.decompose()
            
            # Extract text
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)
            
            if not text.strip():
                raise ValueError("No text content found in the HTML. The page may be empty or require JavaScript.")
            
            return text
            
        except requests.exceptions.Timeout as e:
            last_exception = e
            if attempt < retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                print(
                    f"Timeout error (attempt {attempt + 1}/{retries}). Retrying in {wait_time} seconds...",
                    file=sys.stderr
                )
                time.sleep(wait_time)
            else:
                raise requests.exceptions.Timeout(
                    f"Request to '{url}' timed out after {timeout} seconds. "
                    f"Tried {retries} times. The server may be slow or unreachable."
                ) from e
                
        except requests.exceptions.ConnectionError as e:
            last_exception = e
            if attempt < retries - 1:
                wait_time = 2 ** attempt
                print(
                    f"Connection error (attempt {attempt + 1}/{retries}). Retrying in {wait_time} seconds...",
                    file=sys.stderr
                )
                time.sleep(wait_time)
            else:
                raise requests.exceptions.ConnectionError(
                    f"Failed to connect to '{url}'. "
                    f"Tried {retries} times. Check your internet connection and verify the URL is correct."
                ) from e
                
        except requests.exceptions.HTTPError as e:
            # Don't retry HTTP errors (4xx, 5xx) except for 5xx server errors
            if response.status_code >= 500 and attempt < retries - 1:
                wait_time = 2 ** attempt
                print(
                    f"Server error {response.status_code} (attempt {attempt + 1}/{retries}). "
                    f"Retrying in {wait_time} seconds...",
                    file=sys.stderr
                )
                time.sleep(wait_time)
                last_exception = e
                continue
            raise
            
        except requests.exceptions.RequestException as e:
            last_exception = e
            if attempt < retries - 1:
                wait_time = 2 ** attempt
                print(
                    f"Request error (attempt {attempt + 1}/{retries}). Retrying in {wait_time} seconds...",
                    file=sys.stderr
                )
                time.sleep(wait_time)
            else:
                raise requests.exceptions.RequestException(
                    f"Error fetching '{url}': {str(e)}. Tried {retries} times."
                ) from e
    
    # If we exhausted all retries, raise the last exception
    if last_exception:
        raise last_exception


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Fetch and extract text content from a web page.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  python scraper.py --url https://example.com
  python scraper.py --url https://example.com --timeout 30
  python scraper.py --url https://example.com --retries 5
        '''
    )
    
    parser.add_argument(
        '--url',
        type=str,
        required=True,
        help='The URL to scrape (must start with http:// or https://)'
    )
    
    parser.add_argument(
        '--timeout',
        type=int,
        default=10,
        help='Request timeout in seconds (default: 10)'
    )
    
    parser.add_argument(
        '--retries',
        type=int,
        default=3,
        help='Number of retry attempts for failed requests (default: 3)'
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.timeout <= 0:
        print("Error: --timeout must be a positive integer", file=sys.stderr)
        sys.exit(1)
    
    if args.retries < 0:
        print("Error: --retries must be a non-negative integer", file=sys.stderr)
        sys.exit(1)
    
    try:
        # Scrape and print the content
        text = scrape_url(args.url, timeout=args.timeout, retries=args.retries)
        print(text)
        
    except requests.exceptions.Timeout as e:
        print(f"Timeout Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except requests.exceptions.ConnectionError as e:
        print(f"Connection Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except requests.exceptions.RequestException as e:
        print(f"Request Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except ValueError as e:
        print(f"Validation Error: {e}", file=sys.stderr)
        sys.exit(1)
        
    except Exception as e:
        print(f"Unexpected Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
