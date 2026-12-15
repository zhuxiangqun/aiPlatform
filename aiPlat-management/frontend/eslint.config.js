import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import tseslint from 'typescript-eslint'
import { defineConfig, globalIgnores } from 'eslint/config'

export default defineConfig([
  globalIgnores(['dist']),
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
    },
    rules: {
      // Lauren-style: prose in CLAUDE.md is not enough — fail at edit time.
      // Fix: import from barrels (`../services`, `../components/ui`), not deep modules.
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: [
                '**/services/*',
                '!**/services/index',
                '!**/services/index.ts',
              ],
              message:
                'Do not deep-import services/<module>.ts — use services/index.ts barrel (management CLAUDE §5.1). Fix the import path; do not add a re-export workaround.',
            },
            {
              group: [
                '**/components/ui/*',
                '!**/components/ui/index',
                '!**/components/ui/index.ts',
              ],
              message:
                'Do not deep-import components/ui/<module> — use components/ui barrel (management CLAUDE §5.2). Fix the import path; do not add a re-export workaround.',
            },
          ],
        },
      ],
    },
  },
  // Barrel + intra-package modules may import sibling files.
  {
    files: ['**/services/**', '**/components/ui/**'],
    rules: {
      'no-restricted-imports': 'off',
    },
  },
])
