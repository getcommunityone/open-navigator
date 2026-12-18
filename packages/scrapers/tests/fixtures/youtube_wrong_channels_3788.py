"""Evidence for #3788: non-government channels stored under Alicia AR and Benson AZ.

Resolved 2026-12-18 via YouTube oEmbed + channel page (User-Agent open-navigator).
These rows are fixtures for offline tests and the owner warehouse SQL in
``web_docs/docs/development/youtube-junk-channel-gate.md``. Do not delete bronze;
write a ``manual_seed`` verdict in ``bronze.bronze_youtube_channel_classification``.
"""

from __future__ import annotations

from typing import TypedDict


class WrongChannelCase(TypedDict):
    jurisdiction_id: str
    place: str
    channel_id: str
    handle: str
    author_name: str
    sample_video_ids: list[str]
    sample_titles: list[str]


# Spanish-language personal / news channel whose handle matched "Alicia" (#3788).
ALICIA_AR_WRONG_CHANNEL: WrongChannelCase = {
    "jurisdiction_id": "alicia_0500700",
    "place": "Alicia, Arkansas",
    "channel_id": "UCQknS9TsXJFloZwvGQZYZHQ",
    "handle": "@aliciacity",
    "author_name": "Alicia City",
    "sample_video_ids": ["NWmLT56ccrk", "ceZMQnXvWDE", "mepKrEjaDK4"],
    "sample_titles": [
        "Tele 2 Noticias 26/10/2013 Parte 1",
        "Mi perro Charly y mi gata Rolita.",
        "Tomás Ribotta en vivo. Canción: Del Sol. Córdoba 2 de Julio 2026.",
    ],
}

# Personal channel stored under Benson, Arizona (issue evidence video VxKMJD51Ub0).
BENSON_AZ_WRONG_CHANNEL: WrongChannelCase = {
    "jurisdiction_id": "benson_0405770",
    "place": "Benson, Arizona",
    "channel_id": "UCq7PHkEJTjnsk215RCDuCDA",
    "handle": "@Bensonal",
    "author_name": "Benson alexis",
    "sample_video_ids": ["VxKMJD51Ub0"],
    "sample_titles": ["21 de junio de 2024"],
}

WRONG_CHANNELS_3788: tuple[WrongChannelCase, ...] = (
    ALICIA_AR_WRONG_CHANNEL,
    BENSON_AZ_WRONG_CHANNEL,
)
