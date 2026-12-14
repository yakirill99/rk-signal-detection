/* Тестовый хелпер: монтируем компонент в jsdom и дожидаемся рендера. */

import { StrictMode, act, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { cleanup } from "@testing-library/react";

let root: Root | null = null;
let container: HTMLDivElement | null = null;

export async function mount(node: ReactElement): Promise<HTMLDivElement> {
  cleanup();
  const div = document.createElement("div");
  document.body.appendChild(div);
  container = div;
  root = createRoot(div);
  await act(async () => {
    root!.render(<StrictMode>{node}</StrictMode>);
  });
  return div;
}

export function unmount(): void {
  cleanup();
  if (root) {
    root.unmount();
    root = null;
  }
  if (container) {
    container.remove();
    container = null;
  }
}
