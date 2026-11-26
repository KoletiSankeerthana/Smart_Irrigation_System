/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        agri: {
          50: '#f0f9f3',
          100: '#dcf1e2',
          200: '#bae2c7',
          300: '#8dcca4',
          400: '#5ab07d',
          500: '#389460',
          600: '#29774d',
          700: '#235f3f',
          800: '#1e4c34', // Primary Dark Green
          900: '#1a3f2c',
          950: '#0c2217',
        },
        leaf: {
          50: '#f4fbf6',
          100: '#e5f7ec',
          200: '#ceeed9',
          300: '#a6e0bb',
          400: '#75cb96', // Secondary Light Green
          500: '#48ae70',
          600: '#348e58',
          700: '#2a7147',
          800: '#255a3b',
          900: '#204b32',
        },
        earth: {
          50: '#fbf8f4',
          100: '#f6efe6',
          200: '#ebdeca',
          300: '#ddc7a7',
          400: '#cca980',
          500: '#bf8e62',
          600: '#b07954',
          700: '#936046',
          800: '#784e3c',
          900: '#624133',
        },
        water: {
          50: '#f0f7fe',
          100: '#ddedfc',
          200: '#c2e0fa',
          300: '#98cbf6',
          400: '#67adf0',
          500: '#438de8',
          600: '#2f71dc',
          700: '#275cc9',
          800: '#244ca3',
          900: '#224281',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        'soft': '0 2px 10px rgba(0, 0, 0, 0.04)',
        'card': '0 4px 20px -2px rgba(27, 67, 50, 0.06), 0 2px 6px -1px rgba(0, 0, 0, 0.03)',
        'elevated': '0 10px 30px -4px rgba(27, 67, 50, 0.1), 0 4px 12px -2px rgba(0, 0, 0, 0.04)',
      }
    },
  },
  plugins: [],
};

