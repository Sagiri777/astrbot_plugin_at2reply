# astrbot-plugin-at2reply

Reply with the current platform persona when the bot is mentioned in a group chat.

## Behavior

- Trigger only when the bot is explicitly `@` mentioned in a group chat
- Skip slash commands such as `@bot /help`
- Reuse the current session conversation so the configured persona and history still apply
- If the user only sends `@bot`, the plugin asks the LLM to reply naturally and ask what help is needed

## Notes

- The plugin disables AstrBot's default mention-to-LLM path for matched messages to avoid duplicate replies
- Persona injection still comes from the platform/session conversation configuration
