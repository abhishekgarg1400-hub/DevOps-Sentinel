import "@testing-library/jest-dom";

// Polyfill ResizeObserver for Recharts inside jsdom
globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
