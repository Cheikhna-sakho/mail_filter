import API from "@/config/axiosConfig";
import { mailPageSchema } from "./types/Mail";
import { parseResponse } from "./utils/parseResponse";

const baseURI = "/mails";

export const getMails = async (params: { q?: string; page?: number }) => {
  const { data } = await API.get(baseURI, {
    params: { view: "date", page: params.page ?? 1, q: params.q || undefined },
  });
  return parseResponse(mailPageSchema, data);
};

const mailsApi = {
  getAll: getMails,
};

export default mailsApi;
