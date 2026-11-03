import API from "@/config/axiosConfig";
import { syncStatusSchema } from "./types/Sync";
import { getApiRouteSetterAndBaseURI } from "./utils/getApiRouteSetterAndBaseURI";
import { parseResponse } from "./utils/parseResponse";

const [baseURI, setRoute] = getApiRouteSetterAndBaseURI("/sync");

export const startSync = async () => {
  const { data } = await API.post(baseURI);
  return parseResponse(syncStatusSchema, data);
};

export const getSyncStatus = async () => {
  const { data } = await API.get(setRoute("status"));
  return parseResponse(syncStatusSchema, data);
};

const syncApi = {
  start: startSync,
  getStatus: getSyncStatus,
};

export default syncApi;
