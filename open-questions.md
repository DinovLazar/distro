# open-questions.md — distro

Every decision still waiting for the user. Claude never answers these on the user's behalf. When the user decides, log it in `_project-state/decisions.md`, update the stack log if it is a component, and move the line to **Answered** below.

Options listed here are starting points to research when the question comes up, not recommendations.

## Open

| # | Question | Needed by | Notes |
|---|---|---|---|
| Q1 | Which desktop environment? | Phase 1.01 | Shapes how the Super-key bar is built. Candidates to compare include GNOME, KDE Plasma and lighter options |
| Q2 | Which Fedora release and variant to start from? | Phase 1.02 | For example a classic Fedora spin or an image-based (atomic) Fedora |
| Q3 | How is the image built? | Phase 1.02 | Fedora has several image-building tools; compare when we get there. Must work from an ARM Mac or on the Ubuntu PC |
| Q4 | Package manager | Phase 1.04 | Fedora's default is dnf. Ask before keeping or changing it |
| Q5 | Init system | Phase 1.04 | Fedora's default is systemd. Ask before keeping or changing it |
| Q6 | Which hypervisor on the Ubuntu PC? | Phase 1.03 | |
| Q7 | What is the chat bar built with? | Phase 2.01 | Language and UI toolkit |
| Q8 | Which AI models and providers? | Phase 2.02 | Cloud, local, or both; bring-your-own-key |
| Q9 | What can the agent do without asking? | Phase 2.04 | |
| Q10 | Every preinstalled app | Part 4 | Asked one by one |
| Q11 | Name | Part 5 | |
| Q12 | Licence | Before the first public release | Open source; model not chosen |
| Q13 | Logo, colours, fonts, wallpapers, icons, themes | Part 5 | |

## Answered

| # | Question | Answer | Decision |
|---|---|---|---|
| — | Base | Fedora | D-0.00-1 |
| — | Architectures | x86_64 only | D-0.00-2 |
| — | Where development happens | Mac; VM testing on the Ubuntu PC | D-0.00-3 |
| — | Open source and public repo | Yes; licence open | D-0.00-4 |
| — | Memory and self-building default | Off | D-0.00-6 |
