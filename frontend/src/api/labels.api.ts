import API from "@/config/axiosConfig";
import {
  defaultLabelListSchema,
  folderListSchema,
  labelListSchema,
  onboardingResultSchema,
  type Onboarding,
} from "./types/Label";
import { getApiRouteSetterAndBaseURI } from "./utils/getApiRouteSetterAndBaseURI";
import { parseResponse } from "./utils/parseResponse";

const [baseURI, setRoute] = getApiRouteSetterAndBaseURI("/labels");

export const getLabels = async () => {
  const { data } = await API.get(baseURI);
  return parseResponse(labelListSchema, data);
};

export const getDefaultLabels = async () => {
  const { data } = await API.get(setRoute("defaults"));
  return parseResponse(defaultLabelListSchema, data);
};

/** The existing folders of the connected mailboxes (the inbox is left out by the backend). */
export const getFolders = async () => {
  const { data } = await API.get("/folders");
  return parseResponse(folderListSchema, data);
};

/** The welcome screen in one request: folders kept as labels + default labels ticked. */
export const onboard = async (choices: Onboarding) => {
  const { data } = await API.post("/onboarding", choices);
  return parseResponse(onboardingResultSchema, data);
};

const labelsApi = {
  getAll: getLabels,
  getDefaults: getDefaultLabels,
  getFolders,
  onboard,
};

export default labelsApi;
