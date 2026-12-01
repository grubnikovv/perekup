import type { NextConfig } from "next";

const apiUrl = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
// Static design preview for GitHub Pages: `PREVIEW_EXPORT=1 NEXT_PUBLIC_PREVIEW=1 pnpm build`.
const previewExport = process.env.PREVIEW_EXPORT === "1";
const basePath = process.env.PREVIEW_BASE_PATH ?? "";

const nextConfig: NextConfig = previewExport
  ? { output: "export", basePath, trailingSlash: true, images: { unoptimized: true } }
  : {
      output: "standalone",
      poweredByHeader: false,
      // Same-origin API: the browser talks to /api/*, Next proxies it to FastAPI in dev.
      // In Docker, Caddy routes /api/* straight to the backend and this rewrite is a fallback.
      async rewrites() {
        return [{ source: "/api/:path*", destination: `${apiUrl}/api/:path*` }];
      },
    };

export default nextConfig;
