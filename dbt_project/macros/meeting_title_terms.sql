{#-
    meeting_title_regex (#509): a case-insensitive word test for "this video title names
    a public meeting" (a council / board / commission / committee session, a hearing, a
    workshop, a town meeting...). Used by recent_transcribed_meeting so a government
    channel's promos, ceremonies and announcements ("Veterans Day Proclamation Video",
    "Employee of the Month") don't show up as meetings on the homepage.

    Precision first: a real meeting with an unusual title is left out of that list
    rather than a non-meeting being shown as one. It only narrows an already
    junk-channel-gated set (event_youtube_with_jurisdiction).
-#}

{% macro meeting_title_regex() -%}
\y(meetings?|council|commissions?|commissioners?|boards?|committees?|subcommittees?|sessions?|hearings?|workshops?|trustees|trust|selectboard|select board|selectmen|aldermen|alderpersons|supervisors|assembly|authority|agenda|planning|zoning|budget|caucus|legislature|legislative|special called|eda)\y
{%- endmacro %}

{#-
    event_title_regex / event_title_meeting_word_regex (#4565): a title that names a school or community event
    (a concert, recital, choir, band or music assembly, a graduation, ceremony, parade, banquet, awards, celebration,
    tree lighting, students or graders) is not a meeting unless it also has a meeting word. Used by
    int_not_a_meeting_recording (matched_by = 'event_title'); "WEMS Winter Concert Assembly" passed
    meeting_title_regex on "assembly" and was served as a recent meeting. The meeting-word list is wider than
    meeting_title_regex's own on purpose: any doubt keeps the recording a meeting.
-#}

{% macro event_title_regex() -%}
\y(concerts?|recitals?|musicals?|choirs?|chorus|band|music|veterans day|graduations?|commencements?|ceremony|ceremonies|parade|pep rally|banquets?|awards?|celebration|tree lighting|graders|students?)\y
{%- endmacro %}

{% macro event_title_meeting_word_regex() -%}
\y(meetings?|council|commissions?|commissioners?|boards?|committees?|subcommittees?|sessions?|hearings?|workshops?|trustees|selectboard|select board|selectmen|aldermen|supervisors|legislature|legislative|agenda|budget|planning|zoning|town halls?|forums?|caucus)\y
{%- endmacro %}
