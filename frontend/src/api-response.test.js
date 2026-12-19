import { describe, expect, it } from "vitest";
import { parseApiBody, readAnswer, readApiError } from "./api-response.js";

describe("API response parsing", () => {
  it("reads the Lambda answer response", () => {
    expect(readAnswer({ answer: "  Federalism  " })).toBe("Federalism");
  });

  it("reads a JSON body wrapped by an API integration", () => {
    expect(readAnswer({ body: JSON.stringify({ answer: "Study notes" }) })).toBe("Study notes");
  });

  it("returns a useful API error", () => {
    expect(readApiError({ error: "Sign in required" }, 401)).toBe("Sign in required");
  });

  it("uses a safe fallback for malformed JSON", () => {
    expect(parseApiBody("not-json")).toEqual({});
    expect(readApiError({}, 502)).toContain("502");
  });
});
