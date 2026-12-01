import { defineConfig } from 'vite';
import fs from 'node:fs';
import path from 'node:path';

// The Vite app under tools/citygen is the offline level baker for the Godot game.
// It POSTs generated files to /__bake/<path>, which are written into game/<path>.
const GAME = path.resolve('game');

function bakeWriter() {
  return {
    name: 'bake-writer',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/__bake', (req, res) => {
        const rel = decodeURIComponent((req.url || '').split('?')[0]).replace(/^\/+/, '');
        const dest = path.resolve(GAME, rel);
        if (!dest.startsWith(GAME + path.sep) || rel.includes('..')) { res.statusCode = 400; res.end('bad path'); return; }
        const chunks = [];
        req.on('data', (c) => chunks.push(c));
        req.on('end', () => {
          fs.mkdirSync(path.dirname(dest), { recursive: true });
          fs.writeFileSync(dest, Buffer.concat(chunks));
          res.end('ok');
        });
      });
    },
  };
}

export default defineConfig({
  root: 'tools/citygen',
  base: './',
  plugins: [bakeWriter()],
  server: { watch: { ignored: ['**/raw-assets/**', '**/game/**', '**/engine/**'] } },
});
