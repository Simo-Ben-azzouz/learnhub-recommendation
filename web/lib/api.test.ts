import { describe, expect, it } from "vitest";

import { ApiRequestError, coverUrl, formatDuration, levelLabel } from "./api";

describe("formatDuration", () => {
  it("formats minutes only", () => {
    expect(formatDuration(45)).toBe("45 min");
  });

  it("formats exact hours", () => {
    expect(formatDuration(120)).toBe("2 h");
  });

  it("formats hours and minutes", () => {
    expect(formatDuration(135)).toBe("2 h 15 min");
  });
});

describe("levelLabel", () => {
  it("maps the known levels", () => {
    expect(levelLabel("debutant")).toBe("Débutant");
    expect(levelLabel("intermediaire")).toBe("Intermédiaire");
    expect(levelLabel("avance")).toBe("Avancé");
  });

  it("falls back to the raw value", () => {
    expect(levelLabel("expert")).toBe("expert");
  });
});

describe("coverUrl", () => {
  it("keeps absolute URLs unchanged", () => {
    expect(coverUrl("https://cdn.example/cover.svg")).toBe("https://cdn.example/cover.svg");
  });

  it("keeps relative API paths when no public base is configured", () => {
    expect(coverUrl("/api/v1/covers/x.svg")).toBe("/api/v1/covers/x.svg");
  });
});

describe("ApiRequestError", () => {
  it("exposes status, code and details", () => {
    const error = new ApiRequestError(422, {
      code: "validation_error",
      message: "Requête invalide.",
      details: [{ loc: ["body", "email"] }],
    });

    expect(error).toBeInstanceOf(Error);
    expect(error.status).toBe(422);
    expect(error.code).toBe("validation_error");
    expect(error.message).toBe("Requête invalide.");
    expect(error.details).toEqual([{ loc: ["body", "email"] }]);
  });

  it("defaults the code and message when missing", () => {
    const error = new ApiRequestError(500, { code: "", message: "", details: null });

    expect(error.code).toBe("http_error");
    expect(error.message).toBe("Erreur inattendue.");
  });
});
