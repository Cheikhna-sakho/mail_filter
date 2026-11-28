import API from "@/config/axiosConfig";
import { accountListSchema, accountSchema, type NewImapAccount } from "./types/Account";
import { getApiRouteSetterAndBaseURI } from "./utils/getApiRouteSetterAndBaseURI";
import { parseResponse } from "./utils/parseResponse";

const [baseURI, setRoute] = getApiRouteSetterAndBaseURI("/accounts");

export const getAccounts = async () => {
  const { data } = await API.get(baseURI);
  return parseResponse(accountListSchema, data);
};

export const addImapAccount = async (account: NewImapAccount) => {
  const { data } = await API.post(setRoute("imap"), account);
  return parseResponse(accountSchema, data);
};

export const removeAccount = async (id: number) => {
  await API.delete(setRoute(String(id)));
};

/** Confirms, changes (a name) or takes back (null) the trusted authentication server of a mailbox. */
export const setAuthServer = async (id: number, server: string | null) => {
  const { data } = await API.put(setRoute(`${id}/auth-server`), { server });
  return parseResponse(accountSchema, data);
};

const accountsApi = {
  getAll: getAccounts,
  addImap: addImapAccount,
  remove: removeAccount,
  setAuthServer,
};

export default accountsApi;
