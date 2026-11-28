import { z } from "zod";

const accountStatusSchema = z.enum(["new", "ok", "error"]);
export type AccountStatus = z.infer<typeof accountStatusSchema>;

export const accountSchema = z.object({
  id: z.number(),
  type: z.string(),
  address: z.string(),
  name: z.string(),
  server: z.string().nullable(),
  status: accountStatusSchema,
  error: z.string().nullable(),
  last_sync: z.string().nullable(),
  mail_count: z.number(),
  auth_server: z.string().nullable(),
  auth_server_detected: z.string().nullable(),
  auth_server_detected_mails: z.number(),
  auth_server_mails: z.number(),
});
export type Account = z.infer<typeof accountSchema>;

export const accountListSchema = z.array(accountSchema);

/** Data of the "add a mailbox (IMAP)" form, mirror of NewImapAccount on the backend. */
export const newImapAccountSchema = z.object({
  server: z.string().trim().min(1, { error: "Le serveur IMAP est requis." }),
  port: z
    .number({ error: "Le port doit être un nombre." })
    .int({ error: "Le port doit être un nombre entier." })
    .min(1, { error: "Le port doit être compris entre 1 et 65535." })
    .max(65535, { error: "Le port doit être compris entre 1 et 65535." }),
  address: z.string().trim().pipe(z.email({ error: "L'adresse mail n'est pas valide." })),
  password: z.string().min(1, { error: "Le mot de passe est requis." }),
  name: z.string().trim().optional(),
});
export type NewImapAccount = z.infer<typeof newImapAccountSchema>;
