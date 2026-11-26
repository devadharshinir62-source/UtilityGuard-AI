/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0a0f24',
          800: '#0a0f24',
        },
        charcoal: {
          DEFAULT: '#1c1f2b',
          700: '#2a2e3d',
          800: '#1c1f2b',
          900: '#12141c',
        },
        teal: {
          DEFAULT: '#1abc9c',
          500: '#1abc9c',
          600: '#16a085',
        },
        blue: {
          DEFAULT: '#3498db',
        },
      },
      fontFamily: {
        sans: ['"Inter"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
