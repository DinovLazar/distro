# wisp-projects (Hermes Agent plugin)

Phase 6.02, the projects folder (D-6.02-1 to 4). A project is a folder with its chats (D-4.02-1); the Wisp app keeps the list in `~/.config/wisp/projects.json`.

- **The folder**: `~/Projects`, made at every log-in if missing and pinned once in the Files sidebar by `/usr/libexec/wisp/wisp-projects-folder` (run by `wisp-engine-setup`). Empty at first.
- **Will makes projects himself** (D-6.02-2): when a chat that is in no project turns into new work with files of its own ("build me a website about cats"), Will calls the `wisp_project` tool (`action: start`, a short name). It makes `~/Projects/<name>` (`<name> 2` if taken), adds the project to the list with `made_by: "will"` and moves the chat in. Will works in that folder and tells you in one line. `action: undo` takes it back (the folder goes too while it is empty); Will can only take back projects he made.
- **Opting out** (D-6.02-3): name another folder for a project (Will passes `folder`; the app's New project has "Other folder…"), or switch off "Will makes a project for new work" in the Wisp app's Settings, which writes `~/.config/wisp/projects-folder.json` (`{"on": false}`). With it off Will makes a project only when you ask.
- **What Will is told**: once per chat, and again when the switch changes or the chat joins a project, `pre_llm_call` adds a short note: make a project for new work (on), only when asked (off), or which project the chat is in and its folder.
- **Sharing the list**: the plugin and the app both hold `~/.config/wisp/projects.json.lock` (`flock`) while they change the list, and write beside it before swapping it in.
- **Autonomy**: `~/Will`, `~/Projects` and every project's folder inside the home folder are free folders for the wisp-autonomy plugin (D-2.01-4): on Balanced Will changes files there without asking. Making a project in `~/Projects` asks on Careful only; in a folder elsewhere it asks like any change there.

Tests: `tests/test_wisp_projects.py`.
