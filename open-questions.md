# open-questions.md — distro

Every decision still waiting for the user. Claude never answers these on the user's behalf. When the user decides, log it in `_project-state/decisions.md`, update the stack log if it is a component, and move the line to **Answered** below.

Options listed here are starting points to research when the question comes up, not recommendations.

## Open

| # | Question | Needed by | Notes |
|---|---|---|---|
| Q2 | Which Fedora release and variant to start from? | Phase 1.02 | For example a classic Fedora spin or an image-based (atomic) Fedora |
| Q3 | How is the image built? | Phase 1.02 | Fedora has several image-building tools; compare when we get there. Must work from an ARM Mac or on the Ubuntu PC |
| Q4 | Package manager | Phase 1.04 | Fedora's default is dnf. Ask before keeping or changing it |
| Q5 | Init system | Phase 1.04 | Fedora's default is systemd. Ask before keeping or changing it |
| Q6 | Which hypervisor on the Ubuntu PC? | Phase 1.03 | |
| Q7 | What is the AI app (bar, chat, widget, harness) built with? | Phase 2.01 | Language and UI toolkit |
| Q8 | Which AI models and providers? | Phase 2.02 | Cloud, local, or both; bring-your-own-key |
| Q9 | What can the agent do without asking? | Phase 2.04 | |
| Q10 | Every preinstalled app | Part 5 | Asked one by one |
| Q11 | Name | Part 7 | |
| Q12 | Licence | Before the first public release | Open source; model not chosen |
| Q13 | Logo, colours, fonts, wallpapers, icons, themes | Part 7 | |
| Q15 | What do the yellow, green and gray taskbar dots each mean? | Phase 3.02 | |
| Q16 | Which Hermes Agent features should the full harness have? | Phase 3.04 | |
| Q17 | How does the search bar tell an app or file name from a sentence? What happens when an app is not installed? | Phase 2.02 | |
| Q18 | Which subscriptions can be added in onboarding (besides API keys)? | Phase 4.01 | |
| Q19 | Skill recording: what does "learn" produce, where are recordings kept, and how is privacy handled? | Phase 3.08 | |
| Q20 | Where exactly is the agent folder and what is its full contents list? | Phase 2.05 | The user listed personality, user info, usage plans, memory, crons, CLAUDE.md, instructions, skills, MCPs "and more" |
| Q21 | What else does the agent ask in the onboarding chat? | Phase 4.02 | |
| Q22 | App store: own repo, what it is built with, where its app list comes from | Phase 6.01 | |

## Answered

| # | Question | Answer | Decision |
|---|---|---|---|
| Q1 | Desktop environment | KDE Plasma | D-0.00-8 |
| Q14 | Onboarding items 3 and 4 | Empty by accident; two parts for now, more may come during testing | — |
| — | Which Hermes | Nous Research's Hermes Agent | — |
| — | Base | Fedora | D-0.00-1 |
| — | Architectures | x86_64 only | D-0.00-2 |
| — | Where development happens | Mac; VM testing on the Ubuntu PC | D-0.00-3 |
| — | Open source and public repo | Yes; licence open | D-0.00-4 |
| — | Memory and self-building default | Off | D-0.00-6 |
