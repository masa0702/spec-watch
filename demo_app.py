"""Fictional search fixture; these scenarios intentionally simulate different observed behaviors."""
ITEMS = ("Zebra atlas", "Amber atlas", "Comet atlas", "Blue garden")

def search(query, page=0, *, ordered=True):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("検索語を入力してください")
    hits = [item for item in ITEMS if query.strip().lower() in item.lower()]
    if ordered:
        hits.sort(reverse=True)
    return hits[page * 2:page * 2 + 2]

def results_view(results, *, show_empty=True):
    return {"items": results, "notice": "一致する結果がありません。" if not results and show_empty else ""}

def retry_search(backend, query):
    try:
        return backend(query)
    except TimeoutError:
        return backend(query)
