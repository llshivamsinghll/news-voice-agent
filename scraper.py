import requests
from bs4 import BeautifulSoup
import json
from datetime import datetime

def scrape_toi():
    url = "https://timesofindia.indiatimes.com"
    headers = {"User-Agent": "Mozilla/5.0"}

    print("Scraping Times of India...")
    res = requests.get(url, headers=headers, timeout=10)
    soup = BeautifulSoup(res.text, "html.parser")

    articles = []
    seen = set()

    for tag in soup.find_all("a", href=True):
        title = tag.get_text(strip=True)
        href = tag["href"]

        if len(title) < 40:
            continue
        if title in seen:
            continue

        seen.add(title)

        # category guess karo URL se
        category = "general"
        if "sports" in href or "cricket" in href:
            category = "sports"
        elif "politics" in href or "india" in href:
            category = "politics"
        elif "tech" in href or "gadgets" in href:
            category = "technology"
        elif "world" in href or "international" in href:
            category = "world"
        elif "business" in href or "economy" in href:
            category = "business"

        articles.append({
            "id": len(articles) + 1,
            "title": title,
            "url": href if href.startswith("http") else f"https://timesofindia.indiatimes.com{href}",
            "category": category,
            "summary": title,  # real mein article fetch karke summary banao
            "scraped_at": datetime.now().isoformat()
        })

        if len(articles) >= 60:
            break

    with open("news_data.json", "w", encoding="utf-8") as f:
        json.dump(articles, f, indent=2, ensure_ascii=False)

    print(f"Done! {len(articles)} articles saved to news_data.json")
    return articles


if __name__ == "__main__":
    scrape_toi()