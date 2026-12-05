# Chat-view v0.1 previews (Phase 3.01)

The real chat-view screens (`apps/wisp-chat/`), drawn by Chromium from the
app's own build with a stand-in for Will's engine, on a plain background.
The same screens were also run for real against a Hermes Agent with a stand-in
model in the cloud (chat, streaming, allow/deny, reopening a chat, pictures
and files). Not yet tested in the VM.

| File | What it shows |
|---|---|
| `01-new-chat.png` | A new chat: Will's avatar and a short hint |
| `02-conversation.png` | An earlier chat reopened: user bubbles, Will's Markdown answers, a table, an attached picture and file |
| `04-attached.png` | A picture and a folder added with "+", waiting over the composer |
| `05-allow-deny.png` | Will asks for a yes inside the chat (an always-ask delete: Deny / Allow once) |
| `07-voice.png` | Recording a voice message |
| `09-model-picker.png` | The model and effort picker in the message box (sample model list) |
