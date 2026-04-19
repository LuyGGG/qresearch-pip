import os
import re
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import time
from urllib.parse import urljoin 

# Load environment variables from the .env file
load_dotenv()

def fetch_and_save_articles():
    # Retrieve configuration from environment variables
    target_url = os.getenv("TARGET_RESEARCH_URL")
    base_url = os.getenv("BASE_SITE_URL")

    if not target_url:
        print("Error: TARGET_RESEARCH_URL not found in environment settings.")
        return

    # Create a directory to save the extracted TXT files
    save_directory = "saved_research"
    os.makedirs(save_directory, exist_ok=True)
    print(f"System: Save directory '{save_directory}' is ready.\n")

    with sync_playwright() as p:
        # Launch browser in headless mode
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        print(f"Step 1: Visiting index page {target_url}...")
        
        try:
            # ==========================================
            # Part 1: Crawling the Index
            # ==========================================
            page.goto(target_url, timeout=30000)
            
            # Scroll down to trigger lazy-loading
            page.mouse.wheel(0, 2000)
            page.wait_for_load_state("networkidle")
            time.sleep(3) 
            
            soup = BeautifulSoup(page.content(), 'html.parser')
            all_links = soup.find_all('a')
            
            cleaned_articles = []
            seen_urls = set()
            
            for link in all_links:
                title = link.get_text(strip=True)
                raw_url = link.get('href')
                
                if not raw_url: 
                    continue
                    
                full_url = urljoin(base_url, raw_url)
                
                # Filter out short strings, duplicates, and common non-article pages
                if len(title) > 25 and full_url not in seen_urls and "Contact" not in full_url:
                    cleaned_articles.append({"title": title, "url": full_url})
                    seen_urls.add(full_url)
            
            print(f"--- Step 1 Complete: Found {len(cleaned_articles)} potential articles. ---\n")
            
            # ==========================================
            # Part 2: Loading the Blacklist
            # ==========================================
            blacklist_phrases = []
            try:
                with open("blacklist.txt", "r", encoding="utf-8") as f:
                    # Read line by line, strip whitespace, convert to lowercase, 
                    # and ignore empty lines or comments starting with '#'
                    blacklist_phrases = [
                        line.strip().lower() 
                        for line in f 
                        if line.strip() and not line.startswith('#')
                    ]
                print(f"System: Successfully loaded {len(blacklist_phrases)} phrases from blacklist.txt.")
            except FileNotFoundError:
                print("System Warning: 'blacklist.txt' not found. Running without text filters.")

            # ==========================================
            # Part 3: Deep Dive & Save to TXT
            # ==========================================
            print("\nStep 2: Fetching content and saving to disk...")
            
            for i, article in enumerate(cleaned_articles, 1):
                print(f"\n[{i}/{len(cleaned_articles)}] Processing: {article['title']}")
                
                # Navigate to the specific article
                page.goto(article['url'], timeout=30000)
                page.wait_for_load_state("networkidle")
                time.sleep(2) 
                
                article_soup = BeautifulSoup(page.content(), 'html.parser')
                paragraphs = article_soup.find_all('p')
                
                valid_paragraphs = []
                for p in paragraphs:
                    text = p.get_text(strip=True)
                    
                    # Rule 1: Skip short, meaningless paragraphs
                    if len(text) <= 40:
                        continue
                        
                    # Rule 2: Check against the loaded blacklist
                    is_junk = any(phrase in text.lower() for phrase in blacklist_phrases)
                    if is_junk:
                        continue
                        
                    valid_paragraphs.append(text)
                
                # Join the clean paragraphs with double newlines
                full_text = "\n\n".join(valid_paragraphs)
                
                if not full_text:
                    print("   -> Warning: No valid content extracted. Skipping file save.")
                    continue
                
                # ==========================================
                # Part 4: File Saving Logic
                # ==========================================
                # Sanitize the title to create a valid Windows/Mac filename
                safe_filename = re.sub(r'[\\/*?:"<>|]', "", article['title'])
                safe_filename = safe_filename[:100] # Truncate if too long
                
                file_path = os.path.join(save_directory, f"{safe_filename}.txt")
                
                # Write to TXT file
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(f"Title: {article['title']}\n")
                    f.write(f"Source URL: {article['url']}\n")
                    f.write("="*50 + "\n\n")
                    f.write(full_text)
                    
                print(f"   -> Successfully saved to: {file_path}")

        except Exception as e:
            print(f"An error occurred: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    fetch_and_save_articles()
    print("\n--- Pipeline Execution Finished ---")