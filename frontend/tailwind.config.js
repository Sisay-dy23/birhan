/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Design tokens are defined as CSS variables in src/index.css
        // and exposed to Tailwind so every component uses the same palette.
        birhan: {
          50: 'rgb(var(--birhan-50) / <alpha-value>)',
          100: 'rgb(var(--birhan-100) / <alpha-value>)',
          200: 'rgb(var(--birhan-200) / <alpha-value>)',
          300: 'rgb(var(--birhan-300) / <alpha-value>)',
          400: 'rgb(var(--birhan-400) / <alpha-value>)',
          500: 'rgb(var(--birhan-500) / <alpha-value>)',
          600: 'rgb(var(--birhan-600) / <alpha-value>)',
          700: 'rgb(var(--birhan-700) / <alpha-value>)',
          800: 'rgb(var(--birhan-800) / <alpha-value>)',
          900: 'rgb(var(--birhan-900) / <alpha-value>)',
          950: 'rgb(var(--birhan-950) / <alpha-value>)',
        },
        gold: {
          50: 'rgb(var(--gold-50) / <alpha-value>)',
          100: 'rgb(var(--gold-100) / <alpha-value>)',
          200: 'rgb(var(--gold-200) / <alpha-value>)',
          300: 'rgb(var(--gold-300) / <alpha-value>)',
          400: 'rgb(var(--gold-400) / <alpha-value>)',
          500: 'rgb(var(--gold-500) / <alpha-value>)',
          600: 'rgb(var(--gold-600) / <alpha-value>)',
          700: 'rgb(var(--gold-700) / <alpha-value>)',
          800: 'rgb(var(--gold-800) / <alpha-value>)',
          900: 'rgb(var(--gold-900) / <alpha-value>)',
        },
        teal: {
          50: 'rgb(var(--teal-50) / <alpha-value>)',
          100: 'rgb(var(--teal-100) / <alpha-value>)',
          200: 'rgb(var(--teal-200) / <alpha-value>)',
          300: 'rgb(var(--teal-300) / <alpha-value>)',
          400: 'rgb(var(--teal-400) / <alpha-value>)',
          500: 'rgb(var(--teal-500) / <alpha-value>)',
          600: 'rgb(var(--teal-600) / <alpha-value>)',
          700: 'rgb(var(--teal-700) / <alpha-value>)',
          800: 'rgb(var(--teal-800) / <alpha-value>)',
          900: 'rgb(var(--teal-900) / <alpha-value>)',
        },
        canvas: 'rgb(var(--canvas) / <alpha-value>)',
        ink: 'rgb(var(--ink) / <alpha-value>)',
      },
      boxShadow: {
        card: '0 1px 2px rgba(16, 42, 67, 0.04), 0 8px 24px -12px rgba(16, 42, 67, 0.14)',
        lift: '0 2px 4px rgba(16, 42, 67, 0.05), 0 16px 32px -14px rgba(16, 42, 67, 0.24)',
      },
      keyframes: {
        'fade-up': { '0%': { opacity: '0', transform: 'translateY(4px)' }, '100%': { opacity: '1', transform: 'translateY(0)' } },
      },
      animation: {
        'fade-up': 'fade-up 0.28s ease-out both',
      },
    },
  },
  plugins: [],
}
