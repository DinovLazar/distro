import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "../../../design/tokens/tokens.css";
import "./app.css";
import "./harness.css";
import { mount } from "svelte";
import App from "./App.svelte";

export default mount(App, { target: document.getElementById("app")! });
