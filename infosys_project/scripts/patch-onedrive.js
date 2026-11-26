/**
 * Permanent fix for Next.js on Windows OneDrive.
 */
const fs = require('fs');
const path = require('path');

const target = path.join(__dirname, '..', 'node_modules', 'next', 'dist', 'lib', 'recursive-delete.js');
if (fs.existsSync(target)) {
  try {
    let content = fs.readFileSync(target, 'utf8');
    if (!content.includes('// ONEDRIVE_EINVAL_PATCH_APPLIED')) {
      const unpatched = /const isSymlink = part\.isSymbolicLink\(\);\s*if \(isSymlink\) \{\s*const linkPath = await _fs\.promises\.readlink\(absolutePath\);\s*try \{\s*const stats = await _fs\.promises\.stat\(\(0, _path\.isAbsolute\)\(linkPath\) \? linkPath : \(0, _path\.join\)\(\(0, _path\.dirname\)\(absolutePath\), linkPath\)\);\s*isDirectory = stats\.isDirectory\(\);\s*\} catch\s*\{\}\s*\}/;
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
      if (unpatched.test(content)) {
        content = content.replace(unpatched, replacement);
        fs.writeFileSync(target, content, 'utf8');
      }
    }
  } catch (e) {}
}
