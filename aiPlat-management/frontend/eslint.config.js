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
      // Fix: import from services barrel (`../services` or `../../services`), not coreApi.ts.
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['**/services/coreApi', '**/services/coreApi.ts'],
              message:
                'Do not import services/coreApi.ts directly — use services/index.ts barrel (management CLAUDE §5.1). Fix the import path; do not add a re-export workaround.',
            },
          ],
        },
      ],
    },
  },
  // Barrel may re-export from coreApi; that is the only allowed consumer.
  {
    files: ['**/services/index.ts'],
    rules: {
      'no-restricted-imports': 'off',
    },
  },
])
