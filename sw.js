self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("fetch", () => {
  // Keeps the app installable without interfering with normal loading
});
