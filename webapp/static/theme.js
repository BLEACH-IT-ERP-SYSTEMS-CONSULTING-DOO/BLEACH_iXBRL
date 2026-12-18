const root = document.documentElement;
root.dataset.theme = localStorage.getItem("theme") ||
  (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
root.lang = localStorage.getItem("language") === "en" ? "en" : "sr-Latn";
