"""Public venues' own event calendars (#3380): registry, polite fetch, parsers, bronze loader.

``python -m scrapers.venues.crawl [--venue ID] [--dry-run]`` reads each venue in the ``public_venue_seed`` seed and lands
its listing in ``bronze.bronze_venue_event``. dbt builds ``venue_event`` from there. Ticket sellers are never fetched.
"""
