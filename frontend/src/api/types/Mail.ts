import { z } from "zod";

export const mailSchema = z.object({
  id: z.number(),
  account_id: z.number(),
  account: z.string(),
  date: z.string().nullable(),
  sender_name: z.string(),
  sender_address: z.string(),
  subject: z.string(),
  excerpt: z.string(),
  source_folder: z.string(),
});
export type Mail = z.infer<typeof mailSchema>;

export const mailPageSchema = z.object({
  mails: z.array(mailSchema),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
});
export type MailPage = z.infer<typeof mailPageSchema>;
