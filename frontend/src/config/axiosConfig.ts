// Access to the FastAPI backend. The frontend only talks to it.
import axios, { AxiosError } from "axios";
import { API_URL } from "@/constants/api";
import { SHARED_CONTENT } from "@/constants/content";
import { interpolate } from "@/utils/content";

const content = SHARED_CONTENT.errors;

const API = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

// Every failure leaves the interceptor as an Error whose message is in French and can be
// shown as is: the screens only ever read `error.message`.
API.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ detail?: unknown }>) => {
    if (!error.response) {
      // No response at all: backend stopped, network down, CORS refusal…
      return Promise.reject(new Error(content.backendDown));
    }
    // FastAPI puts the reason in `detail`: a French sentence for our own errors,
    // a list of issues for its automatic validation errors (422).
    const { detail } = error.response.data ?? {};
    const message =
      typeof detail === "string" ? detail : interpolate(content.status, { status: error.response.status });
    return Promise.reject(new Error(message));
  },
);

export default API;
