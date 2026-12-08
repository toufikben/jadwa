import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";
import "./App.css";

const el = document.getElementById("root");
if (!el) throw new Error("عنصر #root مفقود في index.html");

createRoot(el).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
