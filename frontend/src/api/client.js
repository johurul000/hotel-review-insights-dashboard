const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

async function get(path, params = {}) {
  const url = new URL(`${BASE_URL}${path}`);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, value);
    }
  });

  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`${path} failed: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const api = {
  properties: () => get("/properties/"),
  reviews: (params) => get("/reviews/", params),
  statsSummary: (params) => get("/stats/summary/", params),
  statsTrends: (params) => get("/stats/trends/", params),
  statsTopics: (params) => get("/stats/topics/", params),
};
