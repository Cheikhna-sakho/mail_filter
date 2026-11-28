import { z } from "zod";

const labelTypeSchema = z.enum(["contact", "topic"]);
export type LabelType = z.infer<typeof labelTypeSchema>;

export const labelSchema = z.object({
  id: z.number(),
  type: labelTypeSchema,
  name: z.string(),
  mode: z.string(),
  default_key: z.string().nullable(),
  validated_mails: z.number(),
  proposed_mails: z.number(),
  rules: z.number(),
});
export type Label = z.infer<typeof labelSchema>;
export const labelListSchema = z.array(labelSchema);

/** A label offered on the welcome screen; `label_id` is set once it has been created. */
export const defaultLabelSchema = z.object({
  key: z.string(),
  name: z.string(),
  label_id: z.number().nullable(),
  label_name: z.string().nullable(),
});
export type DefaultLabel = z.infer<typeof defaultLabelSchema>;
export const defaultLabelListSchema = z.array(defaultLabelSchema);

/** A folder the mails were imported from; `label_id` is set once it has been imported as a label. */
export const folderSchema = z.object({
  account_id: z.number(),
  account: z.string(),
  folder: z.string(),
  mail_count: z.number(),
  label_id: z.number().nullable(),
});
export type Folder = z.infer<typeof folderSchema>;
export const folderListSchema = z.array(folderSchema);

/** Body of POST /onboarding, mirror of Onboarding on the backend. */
export type Onboarding = {
  folders: { account_id: number; folder: string; type: LabelType; name: string }[];
  defaults: { key: string }[];
};

export const onboardingResultSchema = z.object({
  labels_created: z.number(),
  mails_imported: z.number(),
  filed: z.number(),
  proposed: z.number(),
});
export type OnboardingResult = z.infer<typeof onboardingResultSchema>;
