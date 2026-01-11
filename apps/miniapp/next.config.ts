import type { NextConfig } from "next"
import fs from 'fs';
import path from 'path';
import { execSync } from 'child_process';

const getVersion = () => {
  try {
    const packageJsonPath = path.join(process.cwd(), 'package.json');
    const content = fs.readFileSync(packageJsonPath, 'utf-8');
    return JSON.parse(content).version;
  } catch (e) {
    console.error('Failed to read package.json version', e);
    return '0.0.0';
  }
};

const getBuildId = () => {
  try {
    return execSync('git rev-parse --short HEAD').toString().trim();
  } catch (e) {
    // Fallback to timestamp if git is not available
    return new Date().toISOString().split('T')[0].replace(/-/g, '');
  }
};

const version = getVersion();
const buildId = getBuildId();

const nextConfig: NextConfig = {
  // Генерировать .next/standalone для продакшн-образа
  output: 'standalone',

  env: {
    NEXT_PUBLIC_APP_VERSION: version,
    NEXT_PUBLIC_BUILD_ID: buildId,
  },
  
  // Proxy API requests to FastAPI server (server-side rewrite)
  async rewrites() {
    return {
      beforeFiles: [],
      afterFiles: [],
      fallback: [
        {
          source: '/api/:path*',
          destination: 'http://api:8000/api/:path*',
        },
      ],
    }
  },
  
};

export default nextConfig;
