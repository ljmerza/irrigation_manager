import json from '@rollup/plugin-json';
import nodeResolve from '@rollup/plugin-node-resolve';
import terser from '@rollup/plugin-terser';
import typescript from '@rollup/plugin-typescript';

const dev = process.env.ROLLUP_WATCH === 'true';

// Single ES module served by panel.py from the integration's www/ dir.
export default {
  input: 'src/irrigation-manager-panel.ts',
  output: {
    file: '../custom_components/irrigation_manager/www/irrigation-manager-panel.js',
    format: 'es',
    sourcemap: dev,
    inlineDynamicImports: true,
  },
  plugins: [
    nodeResolve(),
    json(),
    typescript({ sourceMap: dev, inlineSources: dev }),
    !dev && terser({ ecma: 2022, module: true, format: { comments: false } }),
  ].filter(Boolean),
};
