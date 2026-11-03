import type { z } from "zod";
import { SHARED_CONTENT } from "@/constants/content";

// Checks that the backend answered with the expected shape. A mismatch means the frontend
// and the backend are out of sync: the details go to the console, the user gets a short message.
export function parseResponse<S extends z.ZodType>(schema: S, data: unknown): z.infer<S> {
  const result = schema.safeParse(data);
  if (!result.success) {
    console.error("Unexpected API response", result.error.issues);
    throw new Error(SHARED_CONTENT.errors.unexpectedResponse);
  }
  return result.data;
}
