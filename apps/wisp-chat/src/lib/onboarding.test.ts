// The first-run setup's pages and Meet Will's cards (Phase 7.06).
import { describe, expect, it, vi } from "vitest";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));

import { aboutLine, findZones, firstJobs, setupPages, usesLine, type Zone } from "./onboarding";

describe("setupPages", () => {
  it("skips Wi-Fi and Time zone when they are fine", () => {
    expect(setupPages({ online: true, wifi: true, timezone_needed: false })).toEqual(["welcome", "look", "ai", "try", "ready"]);
  });
  it("shows Wi-Fi only offline with Wi-Fi hardware", () => {
    expect(setupPages({ online: false, wifi: true, timezone_needed: false })).toContain("wifi");
    expect(setupPages({ online: false, wifi: false, timezone_needed: false })).not.toContain("wifi");
  });
  it("shows Time zone when it was never set, after Wi-Fi", () => {
    expect(setupPages({ online: false, wifi: true, timezone_needed: true }).slice(0, 3)).toEqual(["welcome", "wifi", "timezone"]);
  });
});

describe("findZones", () => {
  const zones: Zone[] = [
    { id: "Europe/Skopje", city: "Skopje", region: "Europe" },
    { id: "America/New_York", city: "New York", region: "America" },
    { id: "Europe/Berlin", city: "Berlin", region: "Europe" },
    { id: "America/Argentina/Buenos_Aires", city: "Buenos Aires", region: "America" },
  ];
  it("finds a city by its start, cities first", () => {
    expect(findZones(zones, "sko").map((z) => z.id)).toEqual(["Europe/Skopje"]);
    expect(findZones(zones, "York").map((z) => z.id)).toEqual(["America/New_York"]);
  });
  it("finds by region and by a word of the id", () => {
    expect(findZones(zones, "europe")).toHaveLength(2);
    expect(findZones(zones, "argentina").map((z) => z.city)).toEqual(["Buenos Aires"]);
  });
  it("finds nothing for nothing typed", () => {
    expect(findZones(zones, "  ")).toEqual([]);
  });
  it("stops at max", () => {
    expect(findZones(zones, "e", 1)).toHaveLength(1);
  });
});

describe("Meet Will", () => {
  it("offers three first jobs, from the uses first", () => {
    const jobs = firstJobs(["Coding", "Games"]);
    expect(jobs).toHaveLength(3);
    expect(jobs[0]).toMatch(/website/);
    expect(jobs[1]).toMatch(/games/);
    expect(firstJobs([])).toHaveLength(3);
    expect(new Set(firstJobs(["Everyday things"])).size).toBe(3);
  });
  it("words the about answer", () => {
    expect(aboutLine("Lazar", "")).toBe("Call me Lazar.");
    expect(aboutLine(" ", " ")).toBe("I’d rather not say.");
    expect(aboutLine("Ana", "I study design.")).toBe("Call me Ana. I study design.");
  });
  it("words the uses answer", () => {
    expect(usesLine(["Work", "Coding", "Games"], "")).toBe("Mostly for: work, coding and games");
    expect(usesLine([], "")).toBe("A bit of everything.");
    expect(usesLine([], "Fixing old PCs")).toBe("Mostly for: fixing old PCs");
    expect(usesLine(["Learning about AI"], "Mods")).toBe("Mostly for: learning about AI, plus mods");
  });
});
