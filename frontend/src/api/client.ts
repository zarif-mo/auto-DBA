import axios from "axios";

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_URL ??
    import.meta.env.VITE_API_BASE_URL ??
    "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  const token =
    sessionStorage.getItem("autodba.apiToken") ??
    import.meta.env.VITE_API_TOKEN ??
    (import.meta.env.DEV ? "development-token" : "");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.error?.message ?? error.message ?? "Request failed";
    return Promise.reject(new Error(message));
  },
);

export default api;
