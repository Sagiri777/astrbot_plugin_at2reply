from __future__ import annotations

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At
from astrbot.api.star import Context, Star, register
from astrbot.core.config import AstrBotConfig


class MentionBotFilter(filter.CustomFilter):
    """Only trigger when the bot is explicitly mentioned in group chats."""

    def filter(self, event: AstrMessageEvent, cfg: AstrBotConfig) -> bool:
        if event.is_private_chat():
            return False

        message_text = event.get_message_str().strip()
        if not message_text and not self._has_self_mention(event):
            return False

        # Keep built-in slash commands available when the bot is mentioned.
        if message_text.startswith(("/", "／")):
            return False

        return self._has_self_mention(event)

    @staticmethod
    def _has_self_mention(event: AstrMessageEvent) -> bool:
        self_id = str(event.get_self_id()).strip()
        if not self_id:
            return False

        for component in event.get_messages():
            if isinstance(component, At) and str(component.qq) == self_id:
                return True
        return False


class At2ReplyPlugin(Star):
    def __init__(self, context: Context) -> None:
        super().__init__(context)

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

    @filter.custom_filter(MentionBotFilter, priority=100)
    async def reply_when_mentioned(self, event: AstrMessageEvent):
        """Use the current session persona to reply when the bot is mentioned."""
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
