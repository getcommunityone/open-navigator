"""CommunityOne Navigator MCP server.

Exposes CommunityOne's public local-government data (places, governing bodies, meetings, agendas and minutes) to
AI assistants over the Model Context Protocol. The meeting tools use the same names and arguments as the Open
Publica MCP server (``com.openpublica/civic-meetings``), so a client can use either server, or both, without
changes. Every call goes through the public CommunityOne Navigator API; the server holds no credentials.
"""

__version__ = "0.1.0"
