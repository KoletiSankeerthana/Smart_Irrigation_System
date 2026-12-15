/**
 * Permanent fix for Next.js on Windows OneDrive.
 *
 * Problem:
 * OneDrive Files On-Demand tags files with NTFS reparse points. Node.js `dirent.isSymbolicLink()`
 * returns `true` for these OneDrive tags, but `fs.promises.readlink()` throws:
 * `EINVAL: invalid argument, readlink '...app-build-manifest.json'`
 *
 * Solution:
 * This script patches `next/dist/lib/recursive-delete.js` to catch `EINVAL` on OneDrive reparse points
 * and safely treat them as regular files/directories instead of crashing the Next.js dev server.
 */

const fs = require('fs');
const path = require('path');

if (process.platform !== 'win32') {
  console.log('[patch-onedrive] Non-Windows platform detected; skipping OneDrive NTFS patch.');
  process.exit(0);
}

const TARGET_FILES = [
  path.join(__dirname, '..', 'node_modules', 'next', 'dist', 'lib', 'recursive-delete.js'),
  path.join(__dirname, '..', 'infosys_project', 'node_modules', 'next', 'dist', 'lib', 'recursive-delete.js'),
];

let patchedAny = false;

TARGET_FILES.forEach((filePath) => {
  if (!fs.existsSync(filePath)) {
    return;
  }

  try {
    let content = fs.readFileSync(filePath, 'utf8');

    // Check if already patched
    if (content.includes('// ONEDRIVE_EINVAL_PATCH_APPLIED')) {
      console.log(`[patch-onedrive] Already patched: ${path.relative(process.cwd(), filePath)}`);
      patchedAny = true;
      return;
    }

    const unpatchedPattern = /const isSymlink = part\.isSymbolicLink\(\);\s*if \(isSymlink\) \{\s*const linkPath = await _fs\.promises\.readlink\(absolutePath\);\s*try \{\s*const stats = await _fs\.promises\.stat\(\(0, _path\.isAbsolute\)\(linkPath\) \? linkPath : \(0, _path\.join\)\(\(0, _path\.dirname\)\(absolutePath\), linkPath\)\);\s*isDirectory = stats\.isDirectory\(\);\s*\} catch\s*\{\}\s*\}/;

    const replacement = `// ONEDRIVE_EINVAL_PATCH_APPLIED
        let isSymlink = part.isSymbolicLink();
        if (isSymlink) {
            try {
                const linkPath = await _fs.promises.readlink(absolutePath);
                try {
                    const stats = await _fs.promises.stat((0, _path.isAbsolute)(linkPath) ? linkPath : (0, _path.join)((0, _path.dirname)(absolutePath), linkPath));
                    isDirectory = stats.isDirectory();
                } catch {}
            } catch {
                isSymlink = false;
                try {
                    const stats = await _fs.promises.stat(absolutePath);
                    isDirectory = stats.isDirectory();
                } catch {
                    isDirectory = false;
                }
            }
        }`;

    if (unpatchedPattern.test(content)) {
      content = content.replace(unpatchedPattern, replacement);
      fs.writeFileSync(filePath, content, 'utf8');
      console.log(`[patch-onedrive] Successfully patched: ${path.relative(process.cwd(), filePath)}`);
      patchedAny = true;
    } else {
      // Fallback substring search if whitespace differs
      const targetStr = 'const linkPath = await _fs.promises.readlink(absolutePath);';
      if (content.includes(targetStr)) {
        content = content.replace(
          'const isSymlink = part.isSymbolicLink();',
          '// ONEDRIVE_EINVAL_PATCH_APPLIED\n        let isSymlink = part.isSymbolicLink();'
        );
        content = content.replace(
          targetStr,
          `try {\n                const linkPath = await _fs.promises.readlink(absolutePath);`
        );
        content = content.replace(
          `} catch  {}
        }`,
          `} catch {}
            } catch {
                isSymlink = false;
                try {
                    const stats = await _fs.promises.stat(absolutePath);
                    isDirectory = stats.isDirectory();
                } catch {
                    isDirectory = false;
                }
            }
        }`
        );
        fs.writeFileSync(filePath, content, 'utf8');
        console.log(`[patch-onedrive] Fallback patched: ${path.relative(process.cwd(), filePath)}`);
        patchedAny = true;
      } else {
        console.warn(`[patch-onedrive] Target pattern not found in: ${filePath}`);
      }
    }
  } catch (err) {
    console.error(`[patch-onedrive] Error patching ${filePath}:`, err.message);
  }
});

if (patchedAny) {
  console.log('[patch-onedrive] Next.js OneDrive readlink EINVAL patch is active.');
}

// Clear stale OneDrive-synced .next cache before `npm run dev` starts to prevent startup hangs
if (process.env.npm_lifecycle_event === 'predev') {
  const nextDir = path.join(__dirname, '..', '.next');
  if (fs.existsSync(nextDir)) {
    try {
      fs.rmSync(nextDir, { recursive: true, force: true, maxRetries: 2, retryDelay: 150 });
      console.log('[patch-onedrive] Cleared stale .next cache for clean startup.');
    } catch (err) {
      console.warn('[patch-onedrive] Could not clear .next cache:', err.message);
    }
  }
}
