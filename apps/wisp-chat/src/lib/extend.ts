// The switch button (Phase 3.03): chat-view <-> extended-view.
//
// Extended-view's two panels pop out on both sides of the chat (D-3.03-2):
// the window grows by one panel's width to the left and to the right, so
// the chat stays where it was on screen, and shrinks back on the way out.
// With no room on the screen the window fills it instead.
//
// On GNOME the Wisp extension moves the window (Wayland apps can't place
// their own windows). Without it the app resizes itself: on Wayland the
// window then grows to the right only.
import { currentMonitor, getCurrentWindow, LogicalPosition, LogicalSize } from "@tauri-apps/api/window";
import { shellExtend } from "./link";

/** Width of each side panel, in CSS px. */
export const PANEL = 280;

const win = getCurrentWindow();

/** How the window made room, so switching back undoes just that. */
type Grew = "shell" | "self" | "maximized" | "kept";
let grew: Grew = "kept";

/** Wait until the window's width passes a test, or give up. */
function widthSettles(test: (w: number) => boolean, ms = 300): Promise<void> {
  return new Promise((done) => {
    const until = performance.now() + ms;
    const check = () => (test(window.innerWidth) || performance.now() > until ? done() : requestAnimationFrame(check));
    check();
  });
}

/** Make room for the panels. Resolves once the window is wide enough. */
export async function growForPanels(): Promise<void> {
  const before = window.innerWidth;
  if (await win.isMaximized().catch(() => false)) {
    grew = "kept";
    return;
  }
  if (await shellExtend(true, PANEL)) {
    grew = "shell";
  } else {
    grew = await growSelf();
  }
  if (grew !== "kept") await widthSettles((w) => w > before + PANEL);
}

async function growSelf(): Promise<Grew> {
  try {
    const scale = await win.scaleFactor();
    const size = (await win.innerSize()).toLogical(scale);
    const pos = (await win.outerPosition()).toLogical(scale);
    const monitor = await currentMonitor();
    const area = monitor ? monitor.workArea.size.toLogical(monitor.scaleFactor) : null;
    const width = size.width + 2 * PANEL;
    if (area && width > area.width) {
      await win.maximize();
      return "maximized";
    }
    await win.setSize(new LogicalSize(width, size.height));
    await win.setPosition(new LogicalPosition(Math.max(0, pos.x - PANEL), pos.y)).catch(() => {});
    return "self";
  } catch {
    return "kept";
  }
}

/** Give the panels' room back. Resolves once the window has shrunk. */
export async function shrinkAfterPanels(): Promise<void> {
  const before = window.innerWidth;
  const how = grew;
  grew = "kept";
  try {
    if (how === "shell") {
      if (!(await shellExtend(false, PANEL))) return;
    } else if (how === "maximized") {
      await win.unmaximize();
    } else if (how === "self" && !(await win.isMaximized())) {
      const scale = await win.scaleFactor();
      const size = (await win.innerSize()).toLogical(scale);
      const pos = (await win.outerPosition()).toLogical(scale);
      await win.setSize(new LogicalSize(Math.max(420, size.width - 2 * PANEL), size.height));
      await win.setPosition(new LogicalPosition(pos.x + PANEL, pos.y)).catch(() => {});
    } else {
      return;
    }
  } catch {
    return;
  }
  await widthSettles((w) => w < before - PANEL);
}
