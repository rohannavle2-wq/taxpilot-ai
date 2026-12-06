/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#F2F5F9',
          100: '#E2E8F0',
          200: '#C3CFDF',
          500: '#2E4B72',
          600: '#1B3659',
          700: '#132A45',
          800: '#0B2545',
          900: '#071A33',
        },
        mint: {
          50: '#EFFAF7',
          100: '#D6F2EA',
          400: '#3FBFAB',
          500: '#1B998B',
          600: '#157F73',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(11,37,69,0.06), 0 8px 24px -12px rgba(11,37,69,0.18)',
      },
    },
  },
  plugins: [],
}
