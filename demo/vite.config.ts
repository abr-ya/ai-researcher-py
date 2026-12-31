import { defineConfig } from "vitest/config";
import { loadEnv } from "vite";
import react from "@vitejs/plugin-react";

declare const process: { env: Record<string, string | undefined> };

export default defineConfig(({ mode }) => {
  const backend = process.env.DEMO_DEV_BACKEND || "http://127.0.0.1:8000";
  const localBackend = /^https?:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(backend);
  const env = loadEnv(mode, "..", "");
  const apiKey =
    process.env.DEMO_DEV_API_KEY || (localBackend ? env.API_KEY || "" : "");
  const targetOrigin = /^(https?:\/\/[^/]+)/i.exec(backend)?.[1] ?? backend;
  const devOrigin =
    process.env.DEMO_DEV_ORIGIN || (localBackend ? "" : targetOrigin);
  const proxyHeaders: Record<string, string> = {};
  if (apiKey) proxyHeaders["X-API-Key"] = apiKey;
  if (devOrigin) proxyHeaders.Origin = devOrigin;

  return {
    base: "/demo/",
    plugins: [react()],
    server: {
      proxy: {
        "/api/demo": {
          target: backend,
          changeOrigin: true,
          headers: Object.keys(proxyHeaders).length ? proxyHeaders : undefined,
        },
      },
    },
    test: {
      environment: "jsdom",
    },
  };
});
