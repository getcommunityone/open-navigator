"""News items landed in ``bronze.bronze_news_item*`` (design: news-podcast-linking-design, #1667, #1672)."""

# The one open-navigator identity (#3561), the same as ``ingestion.data_centers.community_events.USER_AGENT``; robots.txt
# rules match on its product token, ``open-navigator``. No personal details.
from core_lib.http import USER_AGENT

__all__ = ["USER_AGENT"]
