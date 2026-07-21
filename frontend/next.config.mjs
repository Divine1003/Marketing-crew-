/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // The console is served from the same droplet as the crew API (decisions.md §5).
  // Images come from the brand's own storage; allow them explicitly.
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "plural.health" },
      { protocol: "https", hostname: "pluralpublic.blob.core.windows.net" },
    ],
  },
};
export default nextConfig;
