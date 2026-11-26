const fs = require('fs');

// Permanent fix for OneDrive reparse points on Windows
// Prevents "EINVAL: invalid argument, readlink" crashes during Next.js build / dev
if (fs.promises && fs.promises.readlink) {
  const origReadlink = fs.promises.readlink;
  fs.promises.readlink = async function (p, options) {
    try {
      return await origReadlink.call(fs.promises, p, options);
    } catch (err) {
      if (err && (err.code === 'EINVAL' || err.code === 'UNKNOWN' || err.errno === -4071)) {
        return p;
      }
      throw err;
    }
  };
}
if (fs.readlink) {
  const origReadlinkCb = fs.readlink;
  fs.readlink = function (p, options, callback) {
    if (typeof options === 'function') {
      callback = options;
      options = undefined;
    }
    return origReadlinkCb.call(fs, p, options, (err, linkString) => {
      if (err && (err.code === 'EINVAL' || err.code === 'UNKNOWN' || err.errno === -4071)) {
        return callback(null, p);
      }
      return callback(err, linkString);
    });
  };
}
if (fs.readlinkSync) {
  const origReadlinkSync = fs.readlinkSync;
  fs.readlinkSync = function (p, options) {
    try {
      return origReadlinkSync.call(fs, p, options);
    } catch (err) {
      if (err && (err.code === 'EINVAL' || err.code === 'UNKNOWN' || err.errno === -4071)) {
        return p;
      }
      throw err;
    }
  };
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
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
