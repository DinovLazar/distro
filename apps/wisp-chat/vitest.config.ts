import { defineConfig } from "vitest/config";

// Unit tests run in happy-dom, a small DOM for Node (D-0.00-14).
export default defineConfig({
  test: { environment: "happy-dom", include: ["src/**/*.test.ts"] },
});
