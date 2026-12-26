// Where the extension sends things. Set them before building, in apps/extension/.env.local:
//   VITE_API_URL=https://api.example.com     the API (also the one site the manifest allows)
//   VITE_WEB_URL=https://app.example.com     the web app, where the quiz and the Brain are
// Without them, the local development servers. An empty value counts as not set.
import { LOCAL_API_URL } from "./manifest";

export const API_URL: string = import.meta.env.VITE_API_URL || LOCAL_API_URL;
export const WEB_URL: string = import.meta.env.VITE_WEB_URL || "http://localhost:5173";
