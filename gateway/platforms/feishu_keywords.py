"""
Feishu group message keyword triggers + recent-chat sliding window.

This module is intentionally separate from `feishu.py` so that upstream
changes to the main adapter don't conflict with our custom trigger logic.
To wire it in, `feishu.py` only needs two lines:
  - ``from .feishu_keywords import FeishuKeywordTracker``
  - ``self._keyword_tracker = FeishuKeywordTracker()`` in ``__init__``
  - One call in ``_admit()`` at the mention-required gate.

Upstream-compatible: adding/removing this module has no effect on
anything else.  If the file is absent, the adapter works exactly as
upstream intended.
"""

from __future__ import annotations

import time as _time
from typing import Any, Dict, List, Optional

# ── keyword list ────────────────────────────────────────────────────────────
# Messages containing any of these (case-insensitive sub-string match)
# are routed to the bot without requiring an @-mention.

FEISHU_GROUP_TRIGGER_KEYWORDS: List[str] = [
    "老师", "学习", "分析", "评估", "作业", "题目", "数学", "英语", "语文",
    "功课", "辅导", "检查", "复习", "预习", "提问", "问一问", "怎么做",
    "不会", "不懂", "解题", "答题", "计算", "练习", "课本", "教材",
    "批改", "讲解", "教我", "帮我", "这个题", "那道题",
]

# ── TTL constants ───────────────────────────────────────────────────────────

# After a keyword match, any message from the same chat within this window
# is also routed to the bot (no keyword needed).  Resets on each new message.
FEISHU_GROUP_RECENT_CHATS_TTL_SECONDS: int = 5 * 60  # 5 minutes


# ── tracker ─────────────────────────────────────────────────────────────────

class FeishuKeywordTracker:
    """Tracks keyword hits and maintains a per-chat recent-activity window.

    Usage inside ``FeishuAdapter``::

        self._keyword_tracker = FeishuKeywordTracker()

    Then, in ``_admit()``, at the mention gate::

        if require_mention and not self._mentions_self(message):
            # allow keyword-triggered / recent-chat messages as fallback
            if not self._keyword_tracker.admit(message, chat_id):
                return "group_policy_rejected"
    """

    # ── public API ──────────────────────────────────────────────────────

    def admit(self, message: Any, chat_id: str) -> bool:
        """Return ``True`` if *message* should be admitted into the agent.

        Returns ``True`` when:
        - The message text contains a keyword (case-insensitive), *or*
        - The chat was recently active (within the TTL window).

        Side-effect: updates the recent-chat window for *chat_id* on a hit.
        Expired entries are pruned automatically.
        """
        if not chat_id:
            return False

        raw_content: str = (getattr(message, "content", "") or "").lower()

        # Keyword match → admit + refresh window
        for kw in FEISHU_GROUP_TRIGGER_KEYWORDS:
            if kw in raw_content:
                self._recent_chats[chat_id] = _time.time()
                return True

        # Recent-chat window
        last: float = self._recent_chats.get(chat_id, 0.0)
        now = _time.time()
        if last and (now - last) < FEISHU_GROUP_RECENT_CHATS_TTL_SECONDS:
            self._recent_chats[chat_id] = now
            return True

        # Expired — clean up
        self._recent_chats.pop(chat_id, None)
        return False

    # ── internal state ──────────────────────────────────────────────────

    def __init__(self) -> None:
        self._recent_chats: Dict[str, float] = {}  # chat_id → last-hit timestamp


# ── identity mapping ────────────────────────────────────────────────────────
# Hardcoded mapping from Feishu open_id / user_id to display name.
# Takes precedence over the Lark contact API — so the system prompt
# always shows the correct identity regardless of API success/failure.

FEISHU_KNOWN_USERS: Dict[str, str] = {
    "ou_d791f41a01b5a0d089f690a70aa6c684": "Keith（咩咩爸爸）",
    "ou_c1d2fea8c96464ea47a4216e51c9e9c9": "咩咩",
    "ou_796749162e893dd061c220e37d5d0850": "Rita（咩咩妈妈）",
}


def resolve_identity(open_id: str) -> Optional[str]:
    """Return the known display name for *open_id*, or None if unmapped."""
    if open_id:
        for known_id, name in FEISHU_KNOWN_USERS.items():
            if open_id.strip() == known_id:
                return name
    return None
