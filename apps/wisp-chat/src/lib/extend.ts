// The switch button (Phase 3.03): chat-view <-> extended-view.
//
// Extended-view's two panels pop out on both sides of the chat (D-3.03-2):
// the window grows by one panel's width to the left and to the right, so
// the chat stays where it was on screen, and shrinks back on the way out.
// With no room on the screen the window fills it instead. While extended,
// the window can't be made narrower than the chat's own minimum plus both
// panels (GAP2-11).
//
// On GNOME the Wisp extension moves the window (Wayland apps can't place
// their own windows). Without it the app resizes itself: on Wayland the
// window then grows to the right only. The shell gets the window's width as
// read just before the call, so its CSS px to screen px ratio (GAP2-07)
// compares widths from about the same moment.
import { currentMonitor, getCurrentWindow, LogicalPosition, LogicalSize } from "@tauri-apps/api/window";
import { shellExtend } from "./link";

/** Width of each side panel, in CSS px. */
export const PANEL = 280;

/** Chat-view's smallest window (tauri.conf.json), in CSS px. */
const MIN_WIDTH = 420;
const MIN_HEIGHT = 480;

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
  } else if (await shellExtend(true, PANEL, window.innerWidth)) {
    grew = "shell";
  } else {
    grew = await growSelf();
  }
  if (grew !== "kept") await widthSettles((w) => w > before + PANEL);
  // The shell's glide is still running here (the panels slide in with it),
  // so its minimum waits for the full width: raised mid-glide, it would
  // stretch a narrow window's last frames.
  raiseMinSize(grew === "shell" ? (w) => w >= before + 2 * PANEL - 1 : null);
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
  // Chat-view's minimum first, whatever happens next, so nothing holds the
  // window at extended-view's width.
  await restoreMinSize();
  try {
    if (how === "shell") {
      if (!(await shellExtend(false, PANEL, window.innerWidth))) return;
    } else if (how === "maximized") {
      await win.unmaximize();
    } else if (how === "self" && !(await win.isMaximized())) {
      const scale = await win.scaleFactor();
      const size = (await win.innerSize()).toLogical(scale);
      const pos = (await win.outerPosition()).toLogical(scale);
      await win.setSize(new LogicalSize(Math.max(MIN_WIDTH, size.width - 2 * PANEL), size.height));
      await win.setPosition(new LogicalPosition(pos.x + PANEL, pos.y)).catch(() => {});
    } else {
      return;
    }
  } catch {
    return;
  }
  await widthSettles((w) => w < before - PANEL);
}

// Extended-view's minimum size (GAP2-11). Without it the window can be
// dragged down to chat-view's 420 px while both panels take 560 of it.

/** The pending raise, so restoring always comes after it. */
let raising: Promise<void> = Promise.resolve();
/** False once the panels are on their way out: a pending raise is dropped. */
let wantRaised = false;

/** Raise the minimum, once `grown` passes (or at once without it). */
function raiseMinSize(grown: ((w: number) => boolean) | null) {
  wantRaised = true;
  raising = (async () => {
    if (grown) await widthSettles((w) => !wantRaised || grown(w), 600);
    if (!wantRaised) return;
    await win.setMinSize(new LogicalSize(await extendedMinWidth(), MIN_HEIGHT));
  })().catch(() => {});
}

/** Back to chat-view's minimum. */
async function restoreMinSize(): Promise<void> {
  wantRaised = false;
  await raising;
  await win.setMinSize(new LogicalSize(MIN_WIDTH, MIN_HEIGHT)).catch(() => {});
}

/** The chat's minimum plus both panels, but never wider than the screen. */
async function extendedMinWidth(): Promise<number> {
  let area = window.screen.availWidth;
  try {
    const monitor = await currentMonitor();
    if (monitor) area = monitor.workArea.size.toLogical(monitor.scaleFactor).width;
  } catch {
    // keep the browser's answer
  }
  const wanted = MIN_WIDTH + 2 * PANEL;
  return area > 0 ? Math.max(MIN_WIDTH, Math.min(wanted, area)) : wanted;
}
