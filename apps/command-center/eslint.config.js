import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import base from '../../packages/config/eslint.base.js';

export default [
  ...base,
  { ignores: ['dist', 'public/maplibre'] },
  {
    files: ['src/**/*.{ts,tsx}'],
    languageOptions: { globals: globals.browser },
    plugins: { 'react-hooks': reactHooks },
    rules: { 'react-hooks/rules-of-hooks': 'error', 'react-hooks/exhaustive-deps': 'warn' },
  },
];
