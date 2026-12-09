"""Nói chuyện với model qua Ollama: start(state) chạy luồng nền nhìn màn hình / trả lời câu hỏi; chat() gọi model một lần."""
from ._api import ApiClient, make_client
from ._client import SYSTEM, chat, classify
from ._feed import taste
from ._loop import ASKING, pick_seed, reply_hint, sleepy_note, start, timeline_note, track, weather_note
from ._parse import about_cold, asks_knowledge, sure_knowledge, fix_pronouns, implausible, likes_from, too_similar, parse, parse_activity, parse_explaining, parse_facts, parse_focus, parse_followups, parse_reminder, quick_intent

__all__ = ["ASKING", "about_cold", "asks_knowledge", "sure_knowledge", "classify", "ApiClient", "make_client", "SYSTEM", "chat", "start", "parse", "parse_explaining", "parse_facts", "parse_focus", "parse_followups", "parse_reminder", "quick_intent", "taste", "likes_from", "fix_pronouns", "parse_activity", "pick_seed", "reply_hint", "sleepy_note", "timeline_note", "track", "weather_note", "implausible", "too_similar"]
