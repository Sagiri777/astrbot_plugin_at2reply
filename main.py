from __future__ import annotations

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At, Reply
from astrbot.api.star import Context, Star, register
from astrbot.core.config import AstrBotConfig


class MentionOrQuoteBotFilter(filter.CustomFilter):
    """Trigger on explicit mentions or replies to the bot in group chats."""

    REPLY_TO_SELF_CONFIG_KEY = "reply_when_quoted"

    def filter(self, event: AstrMessageEvent, cfg: AstrBotConfig) -> bool:
        if event.is_private_chat():
            return False

        message_text = event.get_message_str().strip()
        has_self_mention = self._has_self_mention(event)
        replies_to_self = self._replies_to_self(event)
        allow_reply_trigger = bool(cfg.get(self.REPLY_TO_SELF_CONFIG_KEY, True))

        if not message_text and not has_self_mention and not (
            allow_reply_trigger and replies_to_self
        ):
            return False

        # Keep built-in slash commands available when the bot is mentioned or quoted.
        if message_text.startswith(("/", "／")):
            return False

        return has_self_mention or (allow_reply_trigger and replies_to_self)

    @staticmethod
    def _has_self_mention(event: AstrMessageEvent) -> bool:
        self_id = str(event.get_self_id()).strip()
        if not self_id:
            return False

        for component in event.get_messages():
            if isinstance(component, At) and str(component.qq) == self_id:
                return True
        return False

    @staticmethod
    def _replies_to_self(event: AstrMessageEvent) -> bool:
        self_id = str(event.get_self_id()).strip()
        if not self_id:
            return False

        for component in event.get_messages():
            if not isinstance(component, Reply):
                continue

            sender_id = str(getattr(component, "sender_id", "") or "").strip()
            if sender_id and sender_id == self_id:
                return True

        return False


@register("at2reply", "Sagiri777", "群聊中 @ 机器人或引用机器人消息时使用当前人设回复", "1.1.0")
class At2ReplyPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None) -> None:
        super().__init__(context)
        self.config = config

    @staticmethod
    def _build_empty_mention_prompt() -> str:
        return (
            "The user mentioned you without providing any text content. "
            "Reply naturally in character, greet the user briefly, and ask what help "
            "they need. Only output the message you want to send."
        )

    async def _get_or_create_conversation(self, event: AstrMessageEvent):
        curr_cid = await self.context.conversation_manager.get_curr_conversation_id(
            event.unified_msg_origin,
        )
        if not curr_cid:
            curr_cid = await self.context.conversation_manager.new_conversation(
                event.unified_msg_origin,
                platform_id=event.get_platform_id(),
            )

        conversation = await self.context.conversation_manager.get_conversation(
            event.unified_msg_origin,
            curr_cid,
        )
        if conversation is None:
            curr_cid = await self.context.conversation_manager.new_conversation(
                event.unified_msg_origin,
                platform_id=event.get_platform_id(),
            )
            conversation = await self.context.conversation_manager.get_conversation(
                event.unified_msg_origin,
                curr_cid,
        )
        return conversation

    @filter.custom_filter(MentionOrQuoteBotFilter, priority=100)
    async def reply_when_mentioned(self, event: AstrMessageEvent):
        """Use the current session persona to reply when the bot is mentioned or quoted."""
        prompt = event.get_message_str().strip()
        if not prompt:
            prompt = self._build_empty_mention_prompt()

        conversation = await self._get_or_create_conversation(event)
        if conversation is None:
            logger.error("at2reply failed to create conversation for %s", event.unified_msg_origin)
            yield event.plain_result("Failed to create a conversation for this mention.")
            return

        # Prevent the default LLM pipeline from sending a duplicated response.
        event.should_call_llm(True)

        yield event.request_llm(
            prompt=prompt,
            conversation=conversation,
        )
