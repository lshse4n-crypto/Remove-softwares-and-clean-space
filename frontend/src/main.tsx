import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./styles.css";

// 引入 animal-island-ui 样式（按文档要求，否则组件无样式/字体）
import "animal-island-ui/style";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
