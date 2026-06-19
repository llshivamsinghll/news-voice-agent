import json


def load_news() -> list:
    try:
        with open("news_data.json", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("news_data.json not found — run scraper.py first!")
        return []


def get_top_headlines(n: int = 5) -> str:
    articles = load_news()
    if not articles:
        return "No headlines available."
    top = articles[:n]
    lines = [f"{i+1}. {a['title']}" for i, a in enumerate(top)]
    return "\n".join(lines)


def search_by_keyword(query: str, limit: int = 5) -> list:
    articles = load_news()
    query_words = [w for w in query.lower().split() if len(w) > 3]
    results = []

    for article in articles:
        text = (article["title"] + " " + article.get("summary", "")).lower()
        score = sum(1 for w in query_words if w in text)
        if score > 0:
            results.append((score, article))

    results.sort(key=lambda x: x[0], reverse=True)
    return [a for _, a in results[:limit]]


def search_by_category(category: str, limit: int = 5) -> list:
    articles = load_news()
    cat_lower = category.lower()
    results = [a for a in articles if a.get("category", "") == cat_lower]
    return results[:limit]


def get_article_by_id(article_id: int) -> dict | None:
    articles = load_news()
    for a in articles:
        if a.get("id") == article_id:
            return a
    return None


def format_articles(articles: list) -> str:
    if not articles:
        return "No articles found."
    lines = []
    for a in articles:
        lines.append(f"[ID:{a['id']}] {a['title']} ({a.get('category','general')})")
    return "\n".join(lines)