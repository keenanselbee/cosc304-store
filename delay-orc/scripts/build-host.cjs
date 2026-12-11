// Build the offline VST host without rendering or changing any voice banks.
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

function buildHost() {
  if (process.platform !== 'win32') {
    throw new Error('Delay Lama rendering requires Windows. Existing previews work without rebuilding the host.');
  }
  const root = path.resolve(__dirname, '..');
  const compiler = path.join(process.env.WINDIR || 'C:/Windows', 'Microsoft.NET/Framework/v4.0.30319/csc.exe');
  if (!fs.existsSync(compiler)) throw new Error('Missing .NET Framework C# compiler: ' + compiler);
  const executable = path.join(root, 'tools/RenderLama.exe');
  fs.mkdirSync(path.dirname(executable), {recursive: true});
  const result = spawnSync(compiler, [
    '/nologo', '/platform:x86', '/optimize+', '/out:' + executable,
    path.join(root, 'scripts/RenderLama.cs'),
  ], {encoding: 'utf8', timeout: 30000, windowsHide: true});
  if (result.error || result.status !== 0) {
    throw new Error('Could not build the offline host: ' + (result.error || result.stdout + result.stderr));
  }
  return executable;
}

module.exports = {buildHost};
if (require.main === module) {
  try {
    console.log('Built ' + buildHost() + '. No audio assets changed.');
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
