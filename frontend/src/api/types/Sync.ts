import { z } from "zod";

export const syncStatusSchema = z.object({
  running: z.boolean(),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
  new_mails: z.number(),
  errors: z.number(),
});
export type SyncStatus = z.infer<typeof syncStatusSchema>;
