"""News items landed in ``bronze.bronze_news_item*`` (design: news-podcast-linking-design, #1667, #1672)."""

# Same product name as ``ingestion.data_centers.community_events.USER_AGENT`` (robots.txt rules match on it), with a
# purpose that fits every news loader. No personal details.
USER_AGENT = (
    "open-navigator-civic-data/0.1 (local news and meeting coverage reader; "
    "+https://github.com/getcommunityone/open-navigator)"
)
