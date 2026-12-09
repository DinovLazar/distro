import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "../../../design/tokens/tokens.css";
import "./app.css";
import "./harness.css";
import { mount } from "svelte";
import Root from "./Root.svelte";
import { startTheme } from "./lib/theme.svelte";

// The theme goes on <html> before the first screen, so it never flashes
// Wisp Paper first (D-7.04-7). startTheme never throws.
await startTheme();

export default mount(Root, { target: document.getElementById("app")! });
