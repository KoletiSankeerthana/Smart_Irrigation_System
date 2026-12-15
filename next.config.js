/** @type {import('next').NextConfig} */
const backendInternalUrl = (
  process.env.BACKEND_INTERNAL_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  'http://127.0.0.1:8000'
)
  .replace(/\/api\/v1\/?$/, '')
  .replace(/\/+$/, '');

const nextConfig = {
  ...(process.env.NEXT_OUTPUT_STANDALONE === '1' ? { output: 'standalone' } : {}),
  reactStrictMode: true,
  experimental: {
    outputFileTracingExcludes: {
      '*': [
        './backend/**',
        './infosys_project/**',
        './.git/**',
        './.pytest_cache/**',
        './.next/cache/**',
        './docs/**',
        '**/node_modules/@types/**',
        '**/node_modules/typescript/**',
        '**/node_modules/tailwindcss/**',
        '**/node_modules/autoprefixer/**',
        '**/node_modules/postcss/**',
      ],
    },
  },
  async headers() {
    return [
      {
        source: '/sw.js',
        headers: [
          {
            key: 'Content-Type',
            value: 'application/javascript; charset=utf-8',
          },
          {
            key: 'Cache-Control',
            value: 'no-cache, no-store, must-revalidate',
          },
          {
            key: 'Service-Worker-Allowed',
            value: '/',
          },
        ],
      },
      {
        source: '/manifest.json',
        headers: [
          {
            key: 'Content-Type',
            value: 'application/manifest+json; charset=utf-8',
          },
          {
            key: 'Cache-Control',
            value: 'public, max-age=0, must-revalidate',
          },
        ],
      },
    ];
  },
  async rewrites() {
    return [
      {
        source: '/backend-api/:path*',
        destination: `${backendInternalUrl}/api/:path*`,
      },
    ];
  },
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: 'images.unsplash.com',
      },
    ],
  },
};

module.exports = nextConfig;
