// The parts of the harness (Phase 4.01): what extended-view's right panel
// lists. Each one opens as a page inside the panel (D-4.01-1); the rest of
// Part 4 fills those pages in (roadmap.md, 4.03 to 4.06).

export type Part = {
  id: string;
  /** The heading it sits under in the panel. */
  group: "Work" | "Will" | "Setup";
  icon: string;
  name: string;
  /** One line under the name in the list. */
  about: string;
  /** What the page is for, in a sentence. */
  intro: string;
  /** What the page will let you do, once its phase is built. */
  will: string[];
  /** The roadmap phase that builds the page. */
  phase: string;
  /** Parts that exist but are off by default (D-0.00-6). Memory's and
   * Self-building's tags follow their switches (HarnessPanel.svelte). */
  off?: boolean;
};

export const PARTS: Part[] = [
  {
    id: "crons",
    group: "Work",
    icon: "clock",
    name: "Crons",
    about: "Jobs on a schedule",
    intro: "Jobs Will runs on its own, on a schedule you set, like a morning summary.",
    will: [
      "See every job and when it runs next",
      "Make a job by saying what and when",
      "Pause, resume or run one now",
      "Open what a job did: its chats are marked Scheduled",
    ],
    phase: "4.03",
  },
  {
    id: "activity",
    group: "Work",
    icon: "activity",
    name: "Activity",
    about: "What Will did",
    intro: "Will's log: every step it took, in every chat, so you can see what happened and why.",
    will: [
      "Follow what Will does right now",
      "Look back at any step: what it ran, read or changed",
      "Find what went wrong when something fails",
    ],
    phase: "4.04",
  },
  {
    id: "skills",
    group: "Will",
    icon: "skills",
    name: "Skills",
    about: "What Will knows how to do",
    intro: "Skills are ready-made know-how Will can use, like making slides or filling a form.",
    will: [
      "Search Will's skills and turn them on or off",
      "Add new ones from the skill hub",
      "Keep the skills you teach Will by recording your screen (4.07)",
    ],
    phase: "4.03",
  },
  {
    id: "plugins",
    group: "Will",
    icon: "plugin",
    name: "Plugins",
    about: "Add-ons for Will",
    intro: "Plugins change how Will works, like Wisp's own rules for when Will asks before acting.",
    will: ["See which plugins are on", "Turn one on or off", "Add a new plugin"],
    phase: "4.03",
  },
  {
    id: "settings",
    group: "Setup",
    icon: "settings",
    name: "Settings",
    about: "Providers, keys, MCPs",
    intro: "How Will thinks and what it may do.",
    will: [
      "Add an AI provider: an API key, Sign in with ChatGPT, a local model or Claude Code",
      "Pick Will's default model and effort",
      "Add MCP servers, so Will can use more apps and services",
      "Choose how careful Will is: Careful, Balanced or Free",
    ],
    phase: "4.04",
  },
  {
    id: "phone",
    group: "Setup",
    icon: "phone",
    name: "Phone chat",
    about: "Talk from your phone",
    intro: "Talk to Will from your phone, through an app you already use. Those chats show up here with the rest.",
    will: [
      "Connect Telegram, WhatsApp, Signal, Discord or Slack",
      "Choose who may talk to Will",
      "Turn a connection off any time",
    ],
    phase: "4.04",
  },
  {
    id: "usage",
    group: "Work",
    icon: "usage",
    name: "Usage",
    about: "Tokens and cost",
    intro: "How much Will has used, so a bill never surprises you.",
    will: [
      "Tokens and cost per day, for 7, 30 or 90 days",
      "Which models used the most",
      "How much was saved by caching",
    ],
    phase: "4.04",
  },
  {
    id: "memory",
    group: "Will",
    icon: "memory",
    name: "Memory",
    about: "What Will remembers",
    intro: "With memory on, Will remembers things about you and your computer between chats.",
    will: ["Turn memory on or off", "Read what Will remembers", "Change or forget any of it"],
    phase: "4.05",
    off: true,
  },
  {
    id: "self-building",
    group: "Will",
    icon: "build",
    name: "Self-building",
    about: "Will improves Wisp and himself",
    intro: "With self-building on, Will can build add-ons and fixes for Wisp, asking before each change, and learn skills on his own.",
    will: ["Turn self-building on or off", "See what Will has changed", "Undo a change"],
    phase: "4.06",
    off: true,
  },
];

export const GROUPS = ["Work", "Will", "Setup"] as const;
