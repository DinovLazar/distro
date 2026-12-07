// Friendly names for what Will is doing, shown while it works.
const NAMES: Record<string, string> = {
  terminal: "Running a command",
  read_file: "Reading a file",
  write_file: "Writing a file",
  patch: "Editing a file",
  search_files: "Searching files",
  web_search: "Searching the web",
  web_extract: "Reading a web page",
  browser_navigate: "Opening a web page",
  vision_analyze: "Looking at a picture",
  memory: "Remembering",
  todo: "Planning",
  delegate_task: "Asking a helper",
  execute_code: "Running code",
  clarify: "Asking you something",
  wisp_project: "Making a project",
};

export function toolLabel(tool: string): string {
  if (NAMES[tool]) return NAMES[tool];
  if (tool.startsWith("browser_")) return "Using the browser";
  if (tool.startsWith("mcp_")) return "Using a connected app";
  return "Working";
}
